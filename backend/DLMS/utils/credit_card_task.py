# utils/credit_card_tasks.py
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from .db import DB, get_cursor

card_task_logger = logging.getLogger("credit_card_tasks")


# 负债刷新核心函数
def refresh_customer_debt(customer_id):
    """
    刷新客户负债总额：
    总负债 = 所有信用卡已用额度 + 所有未结清贷款剩余本金
    """
    try:
        # 1. 计算信用卡已用额度总和
        card_debt = DB.fetch_one("""
            SELECT COALESCE(SUM(used_limit), 0) as total_card_debt
            FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            WHERE cr.customer_id = %s
        """, (customer_id,))["total_card_debt"] or Decimal("0")

        # 2. 计算未结清贷款剩余本金总和
        loan_debt = DB.fetch_one("""
            SELECT COALESCE(SUM(remaining_principal), 0) as total_loan_debt
            FROM loans l
            WHERE l.customer_id = %s AND l.is_settled = 0
        """, (customer_id,))["total_loan_debt"] or Decimal("0")

        # 3. 总负债
        total_debt = card_debt + loan_debt

        # 4. 更新征信报告
        DB.execute("""
            UPDATE credit_reports 
            SET total_debt = %s, report_date = %s
            WHERE customer_id = %s
        """, (total_debt, date.today(), customer_id))

        return total_debt

    except Exception as e:
        raise Exception(f"刷新客户负债失败：{str(e)}") from e


def calculate_interest_free_days(card_id, consume_date):
    """
    计算单笔消费的免息期（信用卡消费接口调用）
    :param card_id: 信用卡ID
    :param consume_date: 消费日期（datetime.date）
    :return: 免息期天数、还款日等信息
    """
    try:
        # 获取信用卡账单日/还款日
        card = DB.fetch_one("""
            SELECT bill_day, due_day FROM credit_cards WHERE card_id = %s
        """, (card_id,))
        if not card:
            card_task_logger.error(f"信用卡ID {card_id} 不存在，无法计算免息期")
            return {"interest_free_days": 0, "due_date": "", "tips": "信用卡不存在"}

        bill_day = card["bill_day"]
        due_day = card["due_day"]

        # 计算当期账单归属
        if consume_date.day <= bill_day:
            # 消费在账单日前 → 当月还款日
            bill_month = consume_date.month
            bill_year = consume_date.year
        else:
            # 消费在账单日后 → 次月还款日
            bill_month = consume_date.month + 1 if consume_date.month < 12 else 1
            bill_year = consume_date.year if consume_date.month < 12 else consume_date.year + 1

        # 处理月份天数兼容（如2月无30号）
        try:
            due_date = date(bill_year, bill_month, due_day)
        except ValueError:
            due_date = date(bill_year, bill_month + 1, 1) - timedelta(days=1)

        # 计算免息期
        interest_free_days = (due_date - consume_date).days
        return {
            "interest_free_days": interest_free_days,
            "due_date": due_date.strftime("%Y-%m-%d"),
            "tips": f"免息期{interest_free_days}天，需在{due_date.strftime('%Y-%m-%d')}前还款"
        }
    except Exception as e:
        card_task_logger.error(f"计算免息期失败（卡ID：{card_id}）：{str(e)}", exc_info=True)
        return {"interest_free_days": 0, "due_date": "", "tips": f"计算失败：{str(e)}"}


def calculate_credit_card_penalty(card_id):
    """
    计算单张信用卡当日罚息（批量任务调用）
    :param card_id: 信用卡ID
    :return: 当日罚息、累计罚息等
    """
    try:
        # 获取信用卡逾期信息
        card = DB.fetch_one("""
            SELECT 
                cc.current_bill_amount, cc.overdue_days, cc.penalty_rate, 
                cc.is_compound, cc.total_penalty, cc.repay_account_id,
                cr.customer_id
            FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            WHERE cc.card_id = %s AND cc.overdue_days > 0 AND cc.current_bill_amount > 0
        """, (card_id,))

        if not card:
            return {"daily_penalty": 0.0, "total_penalty": 0.0}

        # 计算计息基数（复利/单利）
        if card["is_compound"] == 1:
            penalty_base = Decimal(str(card["current_bill_amount"])) + Decimal(str(card["total_penalty"]))
        else:
            penalty_base = Decimal(str(card["current_bill_amount"]))

        # 计算当日罚息
        penalty_rate = Decimal(str(card["penalty_rate"]))
        overdue_days = card["overdue_days"]
        daily_penalty = penalty_base * penalty_rate * overdue_days
        daily_penalty = daily_penalty.quantize(Decimal('0.00'))

        # 更新信用卡罚息和逾期天数
        new_total_penalty = Decimal(str(card["total_penalty"])) + daily_penalty
        new_bill_amount = Decimal(str(card["current_bill_amount"])) + daily_penalty
        DB.execute("""
            UPDATE credit_cards 
            SET total_penalty = %s, current_bill_amount = %s, overdue_days = overdue_days + 1
            WHERE card_id = %s
        """, (new_total_penalty, new_bill_amount, card_id))

        # 写入罚息流水
        current_time = datetime.now()
        DB.execute("""
            INSERT INTO transactions (
                account_id, tx_date, tx_type, amount, account_balance,
                created_at, related_card_id, penalty_base, penalty_days
            ) VALUES (%s, %s, 'CreditCardOverduePenalty', %s, 0.0, %s, %s, %s, %s)
        """, (
            card["repay_account_id"], current_time, float(daily_penalty),
            current_time, card_id, float(penalty_base), overdue_days
        ))

        # 刷新客户负债
        refresh_customer_debt(card["customer_id"])

        return {
            "daily_penalty": float(daily_penalty),
            "total_penalty": float(new_total_penalty),
            "penalty_base": float(penalty_base),
            "overdue_days": overdue_days + 1
        }
    except Exception as e:
        card_task_logger.error(f"计算罚息失败（卡ID：{card_id}）：{str(e)}", exc_info=True)
        return {"daily_penalty": 0.0, "total_penalty": 0.0}


def batch_calculate_penalty():
    """批量计算所有逾期信用卡的罚息（定时任务核心函数）"""
    try:
        card_task_logger.info("开始执行信用卡罚息批量计算任务")
        # 获取所有逾期信用卡
        overdue_cards = DB.fetch_all("""
            SELECT card_id FROM credit_cards 
            WHERE overdue_days > 0 AND current_bill_amount > 0
        """, ())

        if not overdue_cards:
            card_task_logger.info("无逾期信用卡，罚息计算任务结束")
            return

        # 逐卡计算罚息
        total_daily_penalty = 0.0
        for card in overdue_cards:
            penalty_result = calculate_credit_card_penalty(card["card_id"])
            total_daily_penalty += penalty_result["daily_penalty"]

        card_task_logger.info(
            f"罚息计算任务完成：共处理{len(overdue_cards)}张逾期卡，当日累计罚息{total_daily_penalty:.2f}元"
        )
    except Exception as e:
        card_task_logger.error(f"批量计算罚息失败：{str(e)}", exc_info=True)


def auto_repay_credit_card():
    """信用卡还款日自动扣款（每日8:00/16:00执行，动态筛选当日还款日的卡）"""
    try:
        today = date.today()
        card_task_logger.info(f"开始执行信用卡自动还款任务（筛选当日还款日={today.day}的卡）")

        # 筛选当日还款日且未逾期的信用卡
        due_cards = DB.fetch_all("""
            SELECT 
                cc.card_id, cc.current_bill_amount, cc.total_penalty, cc.repay_account_id,
                a.deposit_balance, a.account_status, cr.customer_id
            FROM credit_cards cc
            LEFT JOIN accounts a ON cc.repay_account_id = a.account_id
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            WHERE cc.due_day = %s AND (cc.current_bill_amount > 0 OR cc.total_penalty > 0) AND cc.overdue_days = 0
            FOR UPDATE  # 行级锁，防止并发扣款
        """, (today.day,))

        print(due_cards)

        if not due_cards:
            card_task_logger.info(f"当日（{today}）无还款日为{today.day}号的信用卡，自动还款任务结束")
            return

        # 逐卡扣款
        success_count = 0
        fail_count = 0
        for card in due_cards:
            try:
                card_id = card["card_id"]
                repay_account_id = card["repay_account_id"]
                # 总应还金额 = 当期账单 + 累计罚息
                current_bill = Decimal(str(card["current_bill_amount"]))
                total_penalty = Decimal(str(card["total_penalty"]))
                total_due = current_bill + total_penalty
                account_balance = Decimal(str(card["deposit_balance"]))
                customer_id = card["customer_id"]

                # 步骤1：基础校验
                if not repay_account_id:
                    card_task_logger.warning(f"卡ID {card_id}：无绑定还款账户，扣款失败")
                    fail_count += 1
                    DB.execute("UPDATE credit_cards SET overdue_days = 1 WHERE card_id = %s", (card_id,))
                    continue

                if card["account_status"] != "Normal":
                    card_task_logger.warning(f"卡ID {card_id}：还款账户状态异常（{card['account_status']}），扣款失败")
                    fail_count += 1
                    DB.execute("UPDATE credit_cards SET overdue_days = 1 WHERE card_id = %s", (card_id,))
                    continue

                if account_balance < total_due:
                    card_task_logger.warning(
                        f"卡ID {card_id}：还款账户余额不足（当前：{account_balance}，需扣：{total_due}），扣款失败")
                    fail_count += 1
                    DB.execute("UPDATE credit_cards SET overdue_days = 1 WHERE card_id = %s", (card_id,))
                    continue

                # 步骤2：使用上下文管理器执行事务
                with get_cursor() as cursor:
                    # 2.1 扣减账户余额
                    new_balance = account_balance - total_due
                    cursor.execute("""
                        UPDATE accounts 
                        SET deposit_balance = %s
                        WHERE account_id = %s
                    """, (new_balance, repay_account_id))

                    # 2.2 写入还款流水
                    current_time = datetime.now()
                    cursor.execute("""
                        INSERT INTO transactions (
                            account_id, tx_date, tx_type, amount, account_balance,
                            created_at, related_card_id
                        ) VALUES (%s, %s, 'CreditCardRepay', %s, %s, %s, %s)
                    """, (
                        repay_account_id,
                        current_time,
                        float(-total_due),  # 负数表示扣款
                        float(new_balance),
                        current_time,
                        card_id
                    ))

                    # 2.3 更新信用卡状态
                    cursor.execute("""
                        UPDATE credit_cards 
                        SET current_bill_amount = 0.00, total_penalty = 0.00, overdue_days = 0
                        WHERE card_id = %s
                    """, (card_id,))

                # 步骤3：刷新客户负债
                refresh_customer_debt(customer_id)

                # 步骤4：记录成功日志
                success_count += 1
                card_task_logger.info(
                    f"卡ID {card_id}：自动还款成功！扣款金额{float(total_due):.2f}元（本金{float(current_bill)}+罚息{float(total_penalty)}），账户剩余余额{float(new_balance):.2f}元"
                )

            except Exception as e:
                # 上下文管理器自动回滚，标记逾期
                fail_count += 1
                card_task_logger.error(f"卡ID {card_id}：还款处理失败 - {str(e)}", exc_info=True)
                DB.execute("UPDATE credit_cards SET overdue_days = 1 WHERE card_id = %s", (card_id,))

        # 任务结束统计
        card_task_logger.info(
            f"自动还款任务完成：成功{success_count}笔，失败{fail_count}笔，总计{len(due_cards)}笔（还款日={today.day}）"
        )
    except Exception as e:
        card_task_logger.error(f"批量自动还款失败：{str(e)}", exc_info=True)


def generate_credit_card_bills():
    """每月账单日生成信用卡账单（每日00:00执行，动态筛选当日账单日的卡）"""
    try:
        from datetime import datetime, date, timedelta
        today = date.today()
        card_task_logger.info(f"开始执行信用卡账单生成任务（筛选当日账单日={today.day}的卡）")

        # 筛选当日账单日的信用卡
        bill_cards = DB.fetch_all("""
            SELECT card_id, bill_day, due_day, customer_id FROM credit_cards WHERE bill_day = %s
        """, (today.day,))

        if not bill_cards:
            card_task_logger.info(f"当日（{today}）无账单日为{today.day}号的信用卡，账单任务结束")
            return

        for card in bill_cards:
            try:
                card_id = card["card_id"]
                bill_day = card["bill_day"]
                print(f"\n处理卡ID {card_id}，账单日={bill_day}")

                # 本月账单日（处理bill_day>当月天数的情况）
                try:
                    current_bill_date = date(today.year, today.month, bill_day)
                except ValueError:
                    current_bill_date = date(today.year, today.month, 1) + timedelta(days=31)
                    current_bill_date = current_bill_date - timedelta(days=current_bill_date.day)

                # 上一账单日 = 本月账单日 - 1个月
                last_bill_date = date(today.year - (1 if today.month == 1 else 0),
                                      12 if today.month == 1 else today.month - 1,
                                      bill_day)

                # 账单周期：上一账单日 00:00 ~ 本月账单日 00:00 前一秒
                start_date = last_bill_date
                end_date = current_bill_date - timedelta(seconds=1)

                # ========== 先查周期内流水数量 ==========
                tx_check = DB.fetch_one("""
                    SELECT COUNT(*) AS count, COALESCE(SUM(ABS(amount)), 0) AS total 
                    FROM transactions 
                    WHERE related_card_id = %s AND tx_type = 'CreditCardUse' AND tx_date BETWEEN %s AND %s
                """, (card_id, start_date, end_date))

                # ========== 统计账单金额 ==========
                bill_amount = tx_check["total"]

                # ========== 更新账单金额 ==========
                DB.execute("""
                    UPDATE credit_cards 
                    SET current_bill_amount = %s, last_bill_date = %s, overdue_days = 0
                    WHERE card_id = %s
                """, (bill_amount, today, card_id))

                print(f"卡ID {card_id}：最终bill_amount = {bill_amount}")
                card_task_logger.info(
                    f"卡ID {card_id}：账单生成成功（{start_date}~{end_date}），金额{float(bill_amount):.2f}元"
                )
            except Exception as e:
                card_task_logger.error(f"卡ID {card['card_id']}：账单生成失败 - {str(e)}", exc_info=True)
                print(f"卡ID {card['card_id']}：处理失败 - {str(e)}")

        card_task_logger.info(f"账单生成任务完成：共处理{len(bill_cards)}张信用卡（账单日={today.day}）")
    except Exception as e:
        card_task_logger.error(f"批量生成账单失败：{str(e)}", exc_info=True)
        print(f"批量生成账单失败：{str(e)}")
