from datetime import timedelta, date
from decimal import Decimal, InvalidOperation
from .db import DB


def money_to_decimal(val):
    """正确转换为Decimal类型"""
    if val is None:
        return None
    try:
        # 先转字符串避免浮点精度丢失，再转Decimal
        return Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return None


def add_transaction_and_update_balance(account_id, tx_type, amount, loan_id=None, plan_id=None):
    """
    事务性操作：插入 transactions 并更新 accounts.deposit_balance/loan_balance
    """

    # 读取账户余额并转为 Decimal
    acc = DB.fetch_one(
        "SELECT deposit_balance, loan_balance FROM accounts WHERE account_id = %s",
        (account_id,)
    )
    if not acc:
        raise ValueError("账户不存在")

    deposit_balance = Decimal(str(acc["deposit_balance"] or "0"))
    loan_balance = Decimal(str(acc["loan_balance"] or "0"))

    amount = Decimal(str(amount))

    new_deposit_balance = deposit_balance
    new_loan_balance = loan_balance

    # 按交易类型更新余额（全部用 Decimal）
    if tx_type == "Deposit":
        new_deposit_balance += amount

    elif tx_type == "Withdrawal":
        new_deposit_balance -= amount

    elif tx_type == "LoanDisbursement":
        new_loan_balance += amount
        new_deposit_balance += amount

    elif tx_type == "LoanPayment":
        # 检查存款余额是否足够支付
        if deposit_balance < amount:
            raise ValueError("账户余额不足，无法完成还款")
        new_deposit_balance += amount  # amount < 0
        new_loan_balance += amount

    elif tx_type == "Interest":
        new_loan_balance += amount

    else:
        raise ValueError("未知交易类型")

    # 插入交易记录（金额与最终余额都用 Decimal）
    tx_sql = """
        INSERT INTO transactions (account_id, tx_date, tx_type, amount, account_balance, 
        related_loan_id, related_plan_id)
        VALUES (%s, NOW(), %s, %s, %s, %s, %s)
    """
    DB.execute(
        tx_sql,
        (
            account_id,
            tx_type,
            amount,  # Decimal
            new_deposit_balance,  # Decimal
            loan_id, plan_id
        )
    )

    # 更新账户余额（Decimal）
    upd_sql = """
        UPDATE accounts
        SET deposit_balance=%s, loan_balance=%s
        WHERE account_id=%s
    """
    DB.execute(
        upd_sql,
        (new_deposit_balance, new_loan_balance, account_id)
    )

    return {
        "deposit_balance": new_deposit_balance,
        "loan_balance": new_loan_balance
    }


def generate_repayment_schedule(principal, annual_rate, months, repayment_method="等额本息", start_date=None):
    """
    生成还款计划
    - principal: float
    - annual_rate: decimal fraction (e.g. 0.053 for 5.3%)
    - months: int
    - repayment_method: '等额本息' or '等额本金'
    - start_date: datetime.date 起始计息日（贷款发放日），若 None 使用今日
    返回 list of dict 每期: {period, due_date, principal_due, interest_due, payment}
    """
    if start_date is None:
        start_date = date.today()
    schedule = []

    r_month = annual_rate / 12.0  # 月利率（等额本息）
    P = float(principal)  # 贷款金额
    n = int(months)  # 总期数

    if repayment_method == "等额本息":
        # A = P * r*(1+r)^n / ((1+r)^n - 1)
        if r_month == 0:  # 退化到等额本金
            monthly_payment = P / n
        else:
            monthly_payment = P * (r_month * (1 + r_month) ** n) / ((1 + r_month) ** n - 1)
        remaining = P
        for i in range(1, n + 1):  # 不同期
            interest = remaining * r_month  # 当期利息
            principal_due = monthly_payment - interest  # 当期本金
            if i == n:
                # 修正最后一期的误差（float 的精度误差）
                principal_due = remaining
                monthly_payment = principal_due + interest
            remaining -= principal_due
            due = add_months(start_date, i)
            schedule.append({
                "period": i,
                "due_date": due.isoformat(),
                "principal_due": round(principal_due, 2),
                "interest_due": round(interest, 2),
                "payment": round(monthly_payment, 2)
            })
    elif repayment_method == "等额本金":
        principal_each = P / n
        remaining = P
        for i in range(1, n + 1):
            interest = remaining * r_month
            principal_due = principal_each
            payment = principal_due + interest
            if i == n:
                # 修正最后一期
                principal_due = remaining
                payment = principal_due + interest
            remaining -= principal_due
            due = add_months(start_date, i)
            schedule.append({
                "period": i,
                "due_date": due.isoformat(),
                "principal_due": round(principal_due, 2),
                "interest_due": round(interest, 2),
                "payment": round(payment, 2)
            })
    else:
        raise ValueError("不支持的还款方式")
    return schedule


def add_months(d: date, months: int):
    """用于计算还款日：把日期 d 加上 months（月），如果目标月日不存在则取该月最后一天"""
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    try:
        return date(year, month, d.day)
    except Exception:
        # 取该月最后一天
        last_day = (date(year, month, 1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        return last_day


def validate_loan_application_params(data):
    """
    贷款申请参数公共校验函数（apply和submit共用）
    :param data: 请求体JSON
    :return: (is_valid, error_msg, validated_params)
    """
    project_id = data.get("project_id")
    applied_amount = money_to_decimal(data.get("applied_amount"))

    try:
        applied_term = int(data.get("applied_term_months"))
    except (TypeError, ValueError):
        return False, "申请期限必须为整数", None

    if not project_id or not isinstance(project_id, (int, float)):
        return False, "project_id 必须为有效数字", None
    if applied_amount is None or applied_amount <= 0:
        return False, "申请金额必须大于0", None
    if applied_term <= 0:
        return False, "申请期限必须大于0", None

    # 合法期限（3/6/12/24/36/48/60）
    valid_terms = {3, 6, 12, 24, 36, 48, 60}
    if applied_term not in valid_terms:
        return False, f"申请期限仅支持{', '.join(map(str, sorted(valid_terms)))}个月", None

    # 项目是否 exist 且 active
    proj = DB.fetch_one("""
        SELECT * FROM loan_projects 
        WHERE project_id = %s
    """, (project_id,))
    if not proj:
        return False, "贷款项目不存在", None
    if not proj["active"]:
        return False, "该贷款项目已下架，无法申请", None

    # 校验 金额/期限 是否在项目范围内
    proj_min_amount = Decimal(str(proj["min_amount"]))
    proj_max_amount = Decimal(str(proj["max_amount"]))
    proj_min_term = int(proj["min_term_months"])
    proj_max_term = int(proj["max_term_months"])

    if applied_amount < proj_min_amount or applied_amount > proj_max_amount:
        return False, f"申请金额超出项目范围（{proj_min_amount} - {proj_max_amount}）", None
    if applied_term < proj_min_term or applied_term > proj_max_term:
        return False, f"申请期限超出项目范围（{proj_min_term} - {proj_max_term} 个月）", None

    # 计算优惠后利率
    disc_sql = """
        SELECT discount_rate FROM discount_policies
        WHERE project_id = %s
          AND (start_date IS NULL OR start_date <= CURDATE())
          AND (end_date IS NULL OR end_date >= CURDATE())
        ORDER BY discount_rate DESC LIMIT 1
    """
    disc = DB.fetch_one(disc_sql, (project_id,))
    discount_rate = Decimal(str(disc["discount_rate"])) if disc else Decimal("0.0000")
    base_rate = Decimal(str(proj["min_annual_rate"]))
    preview_rate = float(base_rate * discount_rate)  # annual

    # 返回校验通过的参数
    validated_params = {
        "project": proj,
        "project_id": project_id,
        "applied_amount": applied_amount,
        "applied_term": applied_term,
        "discount_rate": discount_rate,
        "preview_rate": preview_rate
    }
    return True, "", validated_params


# 还款金额计算函数
# 还款金额计算函数
def calculate_repayment_amount(loan_id, repay_type, repay_amount):
    """
    计算还款金额（本金+利息）
    :param loan_id: 贷款ID
    :param repay_type: full/partial
    :param repay_amount: 部分还款金额（full时忽略）
    :return: dict 包含总还款额、本金/利息拆分、剩余本金、剩余期数
    """
    # 获取贷款基础信息
    loan = DB.fetch_one("""
        SELECT l.remaining_principal, l.annual_rate, l.total_terms, l.paid_terms
        FROM loans l WHERE l.loan_id = %s
    """, (loan_id,))
    if not loan:
        raise ValueError("贷款信息不存在")

    # 统一转换为Decimal保证精度
    remaining_principal = Decimal(str(loan["remaining_principal"])).quantize(Decimal('0.00'))
    annual_rate = Decimal(str(loan["annual_rate"])).quantize(Decimal('0.0000'))
    total_terms = int(loan["total_terms"])
    paid_terms = int(loan["paid_terms"])
    monthly_rate = (annual_rate / 12).quantize(Decimal('0.000000'))  # 月利率

    # 1. 全额还款逻辑
    if repay_type == "full":
        # 获取当期未还计划（优先还第一期）
        current_plan = DB.fetch_one("""
            SELECT principal, interest, total_due 
            FROM repayment_plans 
            WHERE loan_id = %s AND status = 'Pending' 
            ORDER BY term ASC LIMIT 1
        """, (loan_id,))
        if not current_plan:
            raise ValueError("无未还款的还款计划")

        # 全额还款=剩余本金+当期利息（提前结清）
        interest_part = Decimal(str(current_plan["interest"])).quantize(Decimal('0.00'))
        principal_part = remaining_principal  # 剩余本金全额还清
        total_repay = (principal_part + interest_part).quantize(Decimal('0.00'))
        remaining_principal_new = Decimal('0.00')
        remaining_terms = 0  # 全额还款后剩余期数为0

    # 2. 部分还款逻辑
    elif repay_type == "partial":
        if not repay_amount or Decimal(str(repay_amount)) <= 0:
            raise ValueError("部分还款金额必须大于0")
        repay_amount_dec = Decimal(str(repay_amount)).quantize(Decimal('0.00'))

        # 获取所有未还计划（按期数升序）
        pending_plans = DB.fetch_all("""
            SELECT plan_id, term, principal, interest, total_due, paid_principal, paid_interest, paid_total
            FROM repayment_plans 
            WHERE loan_id = %s AND status = 'Pending' 
            ORDER BY term ASC
        """, (loan_id,))
        if not pending_plans:
            raise ValueError("无未还款的还款计划")

        # 初始值
        remaining_repay = repay_amount_dec
        total_principal_part = Decimal("0.00")
        total_interest_part = Decimal("0.00")
        paid_terms_count = 0  # 记录本次还清的期数

        # 依次处理每一期计划，直到金额用完或所有期数还清
        for plan in pending_plans:
            if remaining_repay <= 0:
                break  # 金额用完，停止处理后续期数

            # 当期剩余未还金额 = 当期总应还 - 当期已还
            plan_remaining = (Decimal(str(plan["total_due"])) - Decimal(str(plan["paid_total"]))).quantize(
                Decimal('0.00'))

            if plan_remaining <= 0:
                continue

            # 计算当期可分配的还款金额（不超过当期剩余未还金额）
            allocate_amount = min(remaining_repay, plan_remaining)

            # 拆分本金和利息（按当期本金、利息占比分配）
            total_principal_interest = Decimal(str(plan["principal"])) + Decimal(str(plan["interest"]))
            if total_principal_interest <= 0:
                allocate_principal = allocate_amount
                allocate_interest = Decimal("0.00")
            else:
                principal_ratio = Decimal(str(plan["principal"])) / total_principal_interest
                interest_ratio = Decimal(str(plan["interest"])) / total_principal_interest
                allocate_principal = (allocate_amount * principal_ratio).quantize(Decimal('0.00'))
                allocate_interest = (allocate_amount * interest_ratio).quantize(Decimal('0.00'))

            # 累加本金和利息
            total_principal_part += allocate_principal
            total_interest_part += allocate_interest

            # 判断当期是否还清
            new_paid_principal = (Decimal(str(plan["paid_principal"])) + allocate_principal).quantize(Decimal('0.00'))
            new_paid_interest = (Decimal(str(plan["paid_interest"])) + allocate_interest).quantize(Decimal('0.00'))
            is_plan_paid = (new_paid_principal >= Decimal(str(plan["principal"]))) and (
                    new_paid_interest >= Decimal(str(plan["interest"])))

            if is_plan_paid:
                paid_terms_count += 1

            # 更新剩余还款金额
            remaining_repay = (remaining_repay - allocate_amount).quantize(Decimal('0.00'))

        # 计算总还款额和剩余本金
        total_repay = (total_principal_part + total_interest_part).quantize(Decimal('0.00'))
        remaining_principal_new = (remaining_principal - total_principal_part).quantize(Decimal('0.00'))

        # 计算剩余期数（总期数 - 已还期数 - 本次还清的期数）
        remaining_terms = total_terms - paid_terms - paid_terms_count

        # 确保剩余期数不为负数
        if remaining_terms < 0:
            remaining_terms = 0

        # 如果剩余本金为0，剩余期数也为0
        if remaining_principal_new <= 0:
            remaining_terms = 0

        # 赋值给返回变量
        principal_part = total_principal_part
        interest_part = total_interest_part

    else:
        raise ValueError("还款类型仅支持 full/partial")

    return {
        "total_repay": total_repay,
        "principal_part": principal_part,
        "interest_part": interest_part,
        "remaining_principal": remaining_principal_new,
        "remaining_terms": remaining_terms
    }
