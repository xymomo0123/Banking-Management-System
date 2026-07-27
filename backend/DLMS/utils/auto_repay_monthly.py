from decimal import Decimal
from datetime import date, datetime
from ..utils.db import DB
from ..utils.logger import auto_repay_logger

try:
    from ..views.loan_history import update_loan_overdue_count, update_loan_history_settled
except ImportError as e:
    # 导入失败时兜底，避免任务崩溃
    auto_repay_logger.error(f"导入贷款历史模块失败：{e}")


    def update_loan_overdue_count(loan_id):
        auto_repay_logger.warning(f"未实现update_loan_overdue_count，贷款{loan_id}逾期次数未更新")


    def update_loan_history_settled(loan_id):
        auto_repay_logger.warning(f"未实现update_loan_history_settled，贷款{loan_id}结清记录未更新")


def auto_repay_monthly():
    """月供自动扣款核心逻辑"""
    today = date.today()
    auto_repay_logger.info(f"开始执行月供自动扣款任务，日期：{today}")

    # 按贷款ID分组查询（同一贷款的多期逾期合并扣款）
    loan_plans_map = {}  # 结构：{loan_id: {"plans": [...], "auto_repay_account_id": "...", ...}}

    # 1. 查询当日到期待扣款计划
    current_plans = DB.fetch_all("""
        SELECT 
            rp.plan_id, rp.loan_id, rp.total_due, rp.principal, rp.interest, rp.due_date,
            lc.auto_repay_account_id, a.account_status, a.customer_id, a.deposit_balance,
            l.overdue_rate, l.remaining_principal, l.paid_terms
        FROM repayment_plans rp
        LEFT JOIN loans l ON rp.loan_id = l.loan_id
        LEFT JOIN loan_contracts lc ON l.application_id = lc.application_id
        LEFT JOIN accounts a ON lc.auto_repay_account_id = a.account_id
        WHERE 
            rp.due_date = %s 
            AND rp.status = 'Pending' 
            AND l.is_settled = 0
        FOR UPDATE  # 行级锁，防止并发处理
    """, (today,))

    # 2. 查询该贷款下的历史逾期计划
    for plan in current_plans:
        loan_id = plan["loan_id"]
        # 查该贷款所有逾期未还的计划
        overdue_plans = DB.fetch_all("""
            SELECT 
                rp.plan_id, rp.term, rp.total_due, rp.principal, rp.interest, rp.due_date,
                rp.status, rp.penalty_amount  # penalty_amount：已累计罚息
            FROM repayment_plans rp
            WHERE 
                rp.loan_id = %s 
                AND rp.status = 'Overdue' 
                AND rp.due_date < %s
        """, (loan_id, today))

        # 整合当日计划+逾期计划
        if loan_id not in loan_plans_map:
            loan_plans_map[loan_id] = {
                "auto_repay_account_id": plan["auto_repay_account_id"],
                "account_status": plan["account_status"],
                "customer_id": plan["customer_id"],
                "deposit_balance": Decimal(str(plan["deposit_balance"])),
                "overdue_rate": Decimal(str(plan["overdue_rate"])),  # 逾期年利率
                "remaining_principal": Decimal(str(plan["remaining_principal"])),
                "paid_terms": plan["paid_terms"],
                "current_plans": [plan],  # 当日到期计划
                "overdue_plans": list(overdue_plans)  # 历史逾期计划
            }

    if not loan_plans_map:
        auto_repay_logger.info("当日无到期/逾期还款计划，扣款任务结束")
        return

    auto_repay_logger.info(f"共查询到 {len(loan_plans_map)} 笔贷款需处理扣款（含逾期）")

    # ========== 逐贷款处理扣款（合并当日+逾期计划） ==========
    for loan_id, loan_info in loan_plans_map.items():
        try:
            auto_repay_account_id = loan_info["auto_repay_account_id"]
            account_status = loan_info["account_status"]
            account_balance = loan_info["deposit_balance"]
            overdue_rate = loan_info["overdue_rate"]

            # 步骤1：校验还款账户
            if not auto_repay_account_id:
                auto_repay_logger.error(f"贷款ID {loan_id}：无绑定还款账户，标记所有计划为逾期")
                # 标记当日计划为逾期
                for plan in loan_info["current_plans"]:
                    _update_plan_status(plan["plan_id"], "Overdue", "无绑定还款账户")
                # 更新逾期计划的罚息（累计当日罚息）
                _update_overdue_penalty(loan_id, overdue_rate)
                # ========== 无还款账户逾期，更新逾期次数 ==========
                history_result = update_loan_overdue_count(loan_id)
                if history_result["code"] != 200:
                    auto_repay_logger.warning(f"贷款ID {loan_id}：更新逾期次数失败 - {history_result['message']}")
                continue

            if account_status != "Normal":
                auto_repay_logger.error(f"贷款ID {loan_id}：账户{auto_repay_account_id}状态异常（{account_status}）")
                for plan in loan_info["current_plans"]:
                    _update_plan_status(plan["plan_id"], "Overdue", f"账户状态异常：{account_status}")
                _update_overdue_penalty(loan_id, overdue_rate)
                # ========== 账户状态异常逾期，更新逾期次数 ==========
                history_result = update_loan_overdue_count(loan_id)
                if history_result["code"] != 200:
                    auto_repay_logger.warning(f"贷款ID {loan_id}：更新逾期次数失败 - {history_result['message']}")
                continue

            # 步骤2：计算总扣款金额（当日应还 + 逾期应还 + 逾期罚息）
            total_due = Decimal("0")  # 总应扣金额
            total_principal = Decimal("0")  # 总本金
            total_interest = Decimal("0")  # 总正常利息
            total_penalty = Decimal("0")  # 总逾期罚息
            all_plans = list(loan_info["current_plans"]) + list(loan_info["overdue_plans"])  # 所有待还计划

            # 计算当日计划金额
            for plan in loan_info["current_plans"]:
                total_due += Decimal(str(plan["total_due"]))
                total_principal += Decimal(str(plan["principal"]))
                total_interest += Decimal(str(plan["interest"]))

            # 计算逾期计划金额（含罚息）
            for overdue_plan in loan_info["overdue_plans"]:
                plan_total_due = Decimal(str(overdue_plan["total_due"]))
                # 计算该逾期计划的累计罚息
                penalty = _calculate_penalty(
                    base_amount=plan_total_due,
                    overdue_rate=overdue_rate,
                    due_date=overdue_plan["due_date"],
                    current_date=today,
                    existing_penalty=Decimal(str(overdue_plan["penalty_amount"] or 0))
                )
                total_penalty += penalty
                total_due += (plan_total_due + penalty)  # 逾期计划应还=本金利息+罚息
                total_principal += Decimal(str(overdue_plan["principal"]))
                total_interest += Decimal(str(overdue_plan["interest"]))

            auto_repay_logger.info(
                f"贷款ID {loan_id}：应扣总额={total_due}（本金={total_principal}，利息={total_interest}，罚息={total_penalty}）")

            # 步骤3：校验余额是否足够
            if account_balance < total_due:
                auto_repay_logger.error(
                    f"贷款ID {loan_id}：账户{auto_repay_account_id}余额不足（当前：{account_balance}，需扣：{total_due}）")
                # 标记当日计划为逾期
                for plan in loan_info["current_plans"]:
                    _update_plan_status(plan["plan_id"], "Overdue",
                                        f"账户余额不足：当前{account_balance}元，需扣{total_due}元")
                # 更新所有逾期计划的罚息（累计当日）
                _update_overdue_penalty(loan_id, overdue_rate)
                # ========== 余额不足逾期，更新逾期次数 ==========
                history_result = update_loan_overdue_count(loan_id)
                if history_result["code"] != 200:
                    auto_repay_logger.warning(f"贷款ID {loan_id}：更新逾期次数失败 - {history_result['message']}")
                continue

            # 步骤4：余额足够，执行扣款（复用原有交易函数）
            from ..views.customer import add_transaction_and_update_balance
            tx_result = add_transaction_and_update_balance(
                account_id=auto_repay_account_id,
                tx_type="LoanPayment",
                amount=-total_due,  # 负数表示扣款
                loan_id=loan_id,
                plan_id=None  # 多计划合并扣款，plan_id传None
            )

            # 步骤5：校验扣款后余额（防止极端情况）
            post_balance = Decimal(str(tx_result["deposit_balance"]))
            if post_balance < 0:
                raise ValueError(f"扣款后账户{auto_repay_account_id}余额为负（{post_balance}），触发回滚")

            # 步骤6：更新所有待还计划为已结清
            plan_ids = [p["plan_id"] for p in all_plans]
            if plan_ids:
                DB.execute(f"""
                    UPDATE repayment_plans 
                    SET status = 'Paid', 
                        paid_principal = principal, 
                        paid_interest = interest, 
                        paid_total = total_due + COALESCE(penalty_amount, 0), 
                        paid_at = NOW(),
                        update_time = NOW()
                    WHERE plan_id IN ({','.join(['%s'] * len(plan_ids))})
                """, tuple(plan_ids))

            # 步骤7：更新贷款剩余本金和已还期数
            DB.execute("""
                UPDATE loans 
                SET remaining_principal = remaining_principal - %s,
                    paid_terms = paid_terms + %s,
                    update_time = NOW()
                WHERE loan_id = %s
            """, (total_principal, len(loan_info["current_plans"]), loan_id))

            # 步骤8：校验贷款是否结清
            if loan_info["remaining_principal"] - total_principal <= 0:
                DB.execute("""
                    UPDATE loans 
                    SET is_settled = 1, 
                        settled_at = NOW(),
                        update_time = NOW() 
                    WHERE loan_id = %s
                """, (loan_id,))
                auto_repay_logger.info(f"贷款ID {loan_id} 已全部结清（含逾期罚息）")
                # ========== 贷款结清，更新历史结清记录 ==========
                settle_result = update_loan_history_settled(loan_id)
                if settle_result["code"] != 200:
                    auto_repay_logger.warning(f"贷款ID {loan_id}：更新结清记录失败 - {settle_result['message']}")

            auto_repay_logger.info(
                f"贷款ID {loan_id}：扣款成功！账户{auto_repay_account_id}扣减{total_due}元，剩余余额{post_balance}元"
            )

        except ValueError as ve:
            auto_repay_logger.error(f"贷款ID {loan_id}：扣款业务异常 - {str(ve)}")
            # 标记当日计划为逾期 + 更新罚息
            for plan in loan_info["current_plans"]:
                _update_plan_status(plan["plan_id"], "Overdue", f"扣款失败：{str(ve)}")
            _update_overdue_penalty(loan_id, loan_info["overdue_rate"])
            # ========== 业务异常逾期，更新逾期次数 ==========
            history_result = update_loan_overdue_count(loan_id)
            if history_result["code"] != 200:
                auto_repay_logger.warning(f"贷款ID {loan_id}：更新逾期次数失败 - {history_result['message']}")
        except Exception as e:
            auto_repay_logger.error(f"贷款ID {loan_id}：扣款处理系统异常", exc_info=True)
            # 标记当日计划为逾期 + 更新罚息
            for plan in loan_info["current_plans"]:
                _update_plan_status(plan["plan_id"], "Overdue", f"系统异常：{str(e)}")
            _update_overdue_penalty(loan_id, loan_info["overdue_rate"])
            # ========== 系统异常逾期，更新逾期次数 ==========
            history_result = update_loan_overdue_count(loan_id)
            if history_result["code"] != 200:
                auto_repay_logger.warning(f"贷款ID {loan_id}：更新逾期次数失败 - {history_result['message']}")
            continue

    auto_repay_logger.info(f"月供自动扣款任务执行完成，共处理 {len(loan_plans_map)} 笔贷款")


def _calculate_penalty(base_amount, overdue_rate, due_date, current_date, existing_penalty):
    """
    计算单笔逾期计划的累计罚息
    :param base_amount: 逾期本金+利息总额
    :param overdue_rate: 逾期年利率（Decimal）
    :param due_date: 计划还款日（date）
    :param current_date: 当前日期（date）
    :param existing_penalty: 已累计的罚息（Decimal）
    :return: 累计罚息总额（Decimal）
    """
    overdue_days = (current_date - due_date).days
    if overdue_days <= 0:
        return existing_penalty  # 无逾期，返回已有罚息

    # 罚息公式：罚息 = 逾期本金利息 × 逾期日利率 × 逾期天数
    daily_rate = overdue_rate / Decimal("365")
    daily_penalty = base_amount * daily_rate
    total_penalty = existing_penalty + (daily_penalty * Decimal(str(overdue_days)))
    return total_penalty


def _update_overdue_penalty(loan_id, overdue_rate):
    """
    更新贷款下所有逾期计划的罚息（每日累计）
    """
    try:
        today = date.today()
        # 查询该贷款所有逾期计划
        overdue_plans = DB.fetch_all("""
            SELECT plan_id, total_due, due_date, penalty_amount 
            FROM repayment_plans 
            WHERE loan_id = %s AND status = 'Overdue'
        """, (loan_id,))

        for plan in overdue_plans:
            plan_id = plan["plan_id"]
            base_amount = Decimal(str(plan["total_due"]))
            existing_penalty = Decimal(str(plan["penalty_amount"] or 0))
            # 计算最新罚息
            new_penalty = _calculate_penalty(
                base_amount=base_amount,
                overdue_rate=overdue_rate,
                due_date=plan["due_date"],
                current_date=today,
                existing_penalty=existing_penalty
            )
            # 更新罚息字段
            DB.execute("""
                UPDATE repayment_plans 
                SET penalty_amount = %s, update_time = NOW() 
                WHERE plan_id = %s
            """, (new_penalty, plan_id))

        auto_repay_logger.info(f"贷款ID {loan_id}：已更新{len(overdue_plans)}笔逾期计划的罚息")
    except Exception as e:
        auto_repay_logger.error(f"更新贷款{loan_id}逾期罚息失败", exc_info=True)


def _update_plan_status(plan_id, status, remark):
    """更新还款计划状态"""
    try:
        DB.execute("""
            UPDATE repayment_plans 
            SET status = %s, remark = %s, update_time = NOW()
            WHERE plan_id = %s
        """, (status, remark, plan_id))
    except Exception as e:
        auto_repay_logger.error(f"更新计划{plan_id}状态失败", exc_info=True)
