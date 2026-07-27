from flask import Blueprint, request, jsonify
from decimal import Decimal
from datetime import date, datetime

from ..utils.db import DB
from ..common.decorators import customer_required
from .customer import customer_bp
from ..utils.credit_card_task import refresh_customer_debt


@customer_bp.route("/credit_card/create", methods=["POST"])
@customer_required
def create_credit_card(_current_customer=None, **kwargs):
    """
    客户创建信用卡（强制要求有账户，且绑定合法还款账户）
    请求JSON：
    {
      "bank_name": "招商银行",
      "card_tail": "1234",
      "currency": "CNY",
      "credit_limit": 50000.00,
      "repay_account_id": 123456,  # 还款账户ID（必填）
      "bill_day": 5,
      "due_day": 25
    }
    """
    try:
        customer_id = _current_customer["customer_id"]
        data = request.get_json()
        bill_day = int(data.get("bill_day", 5))  # 默认5号
        due_day = int(data.get("due_day", 25))  # 默认25号

        # ========== 检查客户是否有任何正常账户（无账户直接拒绝） ==========
        has_any_account = DB.fetch_one("""
            SELECT 1 FROM accounts 
            WHERE customer_id = %s AND account_status = 'Normal'
            LIMIT 1
        """, (customer_id,))

        if not has_any_account:
            return jsonify({
                "code": 403,
                "error": "无法创建信用卡：您尚未开立任何有效银行账户",
                "data": {
                    "tips": "请先调用 /accounts/create 接口创建账户，再申请信用卡",
                    "need_create_account": True
                }
            }), 403

        # ========== 校验必填参数 ==========
        required_fields = ["bank_name", "card_tail", "currency", "credit_limit", "repay_account_id"]
        for field in required_fields:
            # 严格校验：字段不存在 或 为空值（0/空字符串等）都算缺失
            if field not in data or data[field] is None or str(data[field]).strip() == "":
                return jsonify({
                    "code": 400,
                    "error": f"缺少必填字段：{field}",
                    "data": None
                }), 400

        # ========== 校验还款账户合法性（必须是本人的正常账户） ==========
        repay_account = DB.fetch_one("""
            SELECT account_id, account_status 
            FROM accounts 
            WHERE account_id = %s AND customer_id = %s AND account_status = 'Normal'
            LIMIT 1
        """, (data["repay_account_id"], customer_id))

        if not repay_account:
            # 告知客户有哪些可用账户
            available_accounts = DB.fetch_all("""
                SELECT account_id FROM accounts 
                WHERE customer_id = %s AND account_status = 'Normal'
            """, (customer_id,))
            account_ids = [acc["account_id"] for acc in available_accounts]

            return jsonify({
                "code": 400,
                "error": "还款账户无效：账户不存在/非本人账户/账户已冻结/注销",
                "data": {
                    "tips": f"您的可用还款账户ID：{account_ids}（请选择其中一个）",
                    "available_accounts_url": "/accounts"  # 供前端拉取账户列表
                }
            }), 400

        # 校验日期合法性（仅允许1-28号）
        if not (1 <= bill_day <= 28) or not (1 <= due_day <= 28):
            return jsonify({
                "code": 400,
                "error": "账单日/还款日仅支持1-28号",
                "data": None
            }), 400

        # 校验还款日需在账单日后（避免逻辑冲突）
        if due_day <= bill_day:
            return jsonify({
                "code": 400,
                "error": "还款日需晚于账单日（建议间隔20天）",
                "data": None
            }), 400

        # ========== 校验征信报告 ==========
        report_id = DB.fetch_one("""
            SELECT report_id FROM credit_reports WHERE customer_id = %s LIMIT 1
        """, (customer_id,))
        if not report_id:
            return jsonify({
                "code": 404,
                "error": "客户未创建征信报告",
                "data": None
            }), 404
        report_id = report_id["report_id"]

        # ========== 创建信用卡（绑定还款账户） ==========
        # 创建信用卡时写入日期配置
        DB.execute("""
            INSERT INTO credit_cards (
                report_id, bank_name, card_tail, currency, 
                credit_limit, used_limit, is_overdue, repay_account_id,
                bill_day, due_day  # 新增日期字段
            ) VALUES (%s, %s, %s, %s, %s, 0.00, 0, %s, %s, %s)
        """, (
            report_id, data["bank_name"], data["card_tail"], data["currency"],
            Decimal(str(data["credit_limit"])), data["repay_account_id"],
            bill_day, due_day  # 传入自定义日期
        ))
        card_id = DB.fetch_one("SELECT LAST_INSERT_ID() as card_id")["card_id"]

        # ========== 刷新客户负债 ==========
        refresh_customer_debt(customer_id)

        # ========== 返回结果 ==========
        return jsonify({
            "code": 201,
            "message": "信用卡创建成功（已绑定还款账户）",
            "data": {
                "card_id": card_id,
                "bank_name": data["bank_name"],
                "card_tail": data["card_tail"],
                "credit_limit": float(data["credit_limit"]),
                "used_limit": 0.00,
                "repay_account_id": data["repay_account_id"],
                "repay_account_status": repay_account["account_status"]
            }
        }), 201

    except Exception as e:
        return jsonify({
            "code": 500,
            "error": "创建信用卡失败，请联系客服",
            "detail": str(e),
            "data": None
        }), 500


@customer_bp.route("/credit_card/<int:card_id>/update_due_day", methods=["POST"])
@customer_required
def update_due_day(_current_customer=None, card_id=None, **kwargs):
    """修改信用卡还款日（需提前1个账单周期生效）"""
    try:
        customer_id = _current_customer["customer_id"]
        new_due_day = int(request.get_json().get("due_day"))

        # 校验日期合法性
        if not (1 <= new_due_day <= 28):
            return jsonify({"code": 400, "error": "还款日仅支持1-28号"}), 400

        # 校验信用卡归属
        card = DB.fetch_one("""
            SELECT bill_day FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            WHERE cc.card_id = %s AND cr.customer_id = %s
        """, (card_id, customer_id))
        if not card:
            return jsonify({"code": 403, "error": "无权修改该信用卡"}), 403

        # 校验还款日需晚于账单日
        if new_due_day <= card["bill_day"]:
            return jsonify({"code": 400, "error": "还款日需晚于账单日"}), 400

        # 更新还款日
        DB.execute("""
            UPDATE credit_cards 
            SET due_day = %s 
            WHERE card_id = %s
        """, (new_due_day, card_id))

        return jsonify({
            "code": 200,
            "message": f"还款日已修改为每月{new_due_day}号（本次账单周期仍按原日期执行）"
        }), 200

    except Exception as e:
        return jsonify({"code": 500, "error": str(e)}), 500


@customer_bp.route("/credit_card/<int:card_id>/use", methods=["POST"])
@customer_required
def use_credit_card(_current_customer=None, card_id=None, **kwargs):
    """使用信用卡（占用额度+账单日内消费同步更新当期账单）"""
    try:
        customer_id = _current_customer["customer_id"]
        data = request.get_json()
        amount = Decimal(str(data.get("amount", 0)))

        if amount <= 0:
            return jsonify({
                "code": 400,
                "error": "使用金额必须大于0",
                "data": None
            }), 400

        # 1. 校验信用卡归属和状态（新增查询 current_bill_amount、bill_day、due_day）
        card = DB.fetch_one("""
            SELECT cc.card_id, cc.credit_limit, cc.used_limit, cc.current_bill_amount,
                   cc.bill_day, cc.due_day, cr.customer_id, a.account_id
            FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            LEFT JOIN accounts a ON cr.customer_id = a.customer_id
            WHERE cc.card_id = %s AND cr.customer_id = %s
        """, (card_id, customer_id))

        if not card:
            return jsonify({
                "code": 403,
                "error": "无权操作该信用卡",
                "data": None
            }), 403

        # 2. 校验额度是否足够
        credit_limit = Decimal(str(card["credit_limit"]))
        used_limit = Decimal(str(card["used_limit"]))
        if used_limit + amount > credit_limit:
            return jsonify({
                "code": 400,
                "error": f"信用卡额度不足（剩余：{float(credit_limit - used_limit)}元）",
                "data": None
            }), 400

        # 3. 更新信用卡已用额度
        new_used_limit = used_limit + amount
        DB.execute("""
            UPDATE credit_cards 
            SET used_limit = %s 
            WHERE card_id = %s
        """, (new_used_limit, card_id))

        # ========== 核心新增：账单日内消费，同步更新当期账单金额 ==========
        today = date.today()
        bill_day = card["bill_day"]
        due_day = card["due_day"]

        # 判断是否在「当期账单日~当期还款日」之间（简化逻辑：当月账单日后、还款日前）
        is_in_current_bill_period = (today.day >= bill_day) and (today.day <= due_day)
        if is_in_current_bill_period:
            current_bill = Decimal(str(card["current_bill_amount"]))
            new_current_bill = current_bill + amount
            # 更新当期账单金额
            DB.execute("""
                UPDATE credit_cards 
                SET current_bill_amount = %s 
                WHERE card_id = %s
            """, (new_current_bill, card_id))
        # ========== 新增结束 ==========

        # 4. 计算交易后数据
        remaining_limit = credit_limit - new_used_limit
        account_id = card["account_id"]
        current_time = datetime.now()

        # 5. 写入交易流水（保持不变）
        DB.execute("""
            INSERT INTO transactions (
                account_id, tx_date, tx_type, amount, account_balance,
                created_at, related_loan_id, related_plan_id, related_card_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            account_id,
            current_time,
            "CreditCardUse",
            -float(amount),
            0.0,
            current_time,
            None,
            None,
            card_id
        ))

        # 6. 刷新客户负债
        refresh_customer_debt(customer_id)

        # 7. 返回结果（新增当期账单金额）
        return jsonify({
            "code": 200,
            "message": f"信用卡使用成功，本次消费{float(amount)}元",
            "data": {
                "card_id": card_id,
                "used_limit": float(new_used_limit),
                "remaining_limit": float(remaining_limit),
                "current_bill_amount": float(new_current_bill) if is_in_current_bill_period else float(
                    card["current_bill_amount"])
            }
        }), 200

    except Exception as e:
        return jsonify({
            "code": 500,
            "error": "信用卡使用失败，请联系客服",
            "detail": str(e),
            "data": None
        }), 500


@customer_bp.route("/credit_card/list", methods=["GET"])
@customer_required
def list_credit_cards(_current_customer=None, **kwargs):
    """查询客户名下所有信用卡"""
    try:
        customer_id = _current_customer["customer_id"]
        cards = DB.fetch_all("""
            SELECT 
                cc.card_id, cc.bank_name, cc.card_tail, cc.currency,
                cc.credit_limit, cc.used_limit, cc.is_overdue
            FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            WHERE cr.customer_id = %s
        """, (customer_id,))

        formatted_cards = []
        for card in cards:
            formatted_cards.append({
                "card_id": card["card_id"],
                "bank_name": card["bank_name"],
                "card_tail": card["card_tail"],
                "currency": card["currency"],
                "credit_limit": float(card["credit_limit"]),
                "used_limit": float(card["used_limit"]),
                "remaining_limit": float(card["credit_limit"] - card["used_limit"]),
                "is_overdue": bool(card["is_overdue"])
            })

        return jsonify({
            "code": 200,
            "message": "查询信用卡列表成功",
            "data": {
                "total": len(formatted_cards),
                "cards": formatted_cards
            }
        }), 200

    except Exception as e:
        return jsonify({
            "code": 500,
            "error": "查询信用卡列表失败，请联系客服",
            "detail": str(e),
            "data": None
        }), 500


@customer_bp.route("/credit_card/<int:card_id>/repay", methods=["POST"])
@customer_required
def repay_credit_card(_current_customer=None, card_id=None, **kwargs):
    """信用卡还款（释放额度+扣减账单金额），写入交易流水"""
    try:
        customer_id = _current_customer["customer_id"]
        data = request.get_json()
        repay_amount = Decimal(str(data.get("amount", 0)))

        if repay_amount <= 0:
            return jsonify({
                "code": 400,
                "error": "还款金额必须大于0",
                "data": None
            }), 400

        # 1. 校验信用卡归属和状态（新增查询 current_bill_amount）
        card = DB.fetch_one("""
            SELECT cc.card_id, cc.credit_limit, cc.used_limit, cc.current_bill_amount,
                   cr.customer_id, a.account_id, a.deposit_balance
            FROM credit_cards cc
            LEFT JOIN credit_reports cr ON cc.report_id = cr.report_id
            LEFT JOIN accounts a ON cr.customer_id = a.customer_id
            WHERE cc.card_id = %s AND cr.customer_id = %s
        """, (card_id, customer_id))

        if not card:
            return jsonify({
                "code": 403,
                "error": "无权操作该信用卡",
                "data": None
            }), 403

        # 2. 校验还款金额（不超过当前账单金额）
        used_limit = Decimal(str(card["used_limit"]))
        current_bill = Decimal(str(card["current_bill_amount"]))  # 当期账单金额

        if repay_amount > used_limit:
            return jsonify({
                "code": 400,
                "error": f"还款金额超过已用额度（已用：{float(used_limit)}元）",
                "data": None
            }), 400

        # 还款金额不能超过当期账单金额（避免超额还款）
        if repay_amount > current_bill:
            return jsonify({
                "code": 400,
                "error": f"还款金额超过当期账单金额（账单：{float(current_bill)}元）",
                "data": None
            }), 400

        # 3. 校验账户余额是否足够
        account_balance = Decimal(str(card["deposit_balance"]))
        if account_balance < repay_amount:
            return jsonify({
                "code": 400,
                "error": f"还款账户余额不足（当前：{float(account_balance)}元）",
                "data": None
            }), 400

        # 4. 扣减账户存款
        new_account_balance = account_balance - repay_amount
        DB.execute("""
            UPDATE accounts 
            SET deposit_balance = %s 
            WHERE account_id = %s
        """, (new_account_balance, card["account_id"]))

        # 5. 更新信用卡已用额度 + 当期账单金额
        new_used_limit = used_limit - repay_amount
        new_current_bill = current_bill - repay_amount  # 扣减账单金额
        DB.execute("""
            UPDATE credit_cards 
            SET used_limit = %s, current_bill_amount = %s  -- 同步更新账单金额
            WHERE card_id = %s
        """, (new_used_limit, new_current_bill, card_id))

        # 6. 写入还款流水
        current_time = datetime.now()
        DB.execute("""
            INSERT INTO transactions (
                account_id, tx_date, tx_type, amount, account_balance,
                created_at, related_loan_id, related_plan_id, related_card_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            card["account_id"],
            current_time,
            "CreditCardRepay",
            -float(repay_amount),
            float(new_account_balance),
            current_time,
            None,
            None,
            card_id
        ))

        # 7. 刷新客户负债
        refresh_customer_debt(customer_id)

        # 8. 返回结果
        return jsonify({
            "code": 200,
            "message": f"信用卡还款成功，本次还款{float(repay_amount)}元",
            "data": {
                "card_id": card_id,
                "used_limit": float(new_used_limit),
                "current_bill_amount": float(new_current_bill),  # 返回更新后的账单金额
                "remaining_limit": float(Decimal(str(card["credit_limit"])) - new_used_limit),
                "account_balance": float(new_account_balance)
            }
        }), 200

    except Exception as e:
        return jsonify({
            "code": 500,
            "error": "信用卡还款失败，请联系客服",
            "detail": str(e),
            "data": None
        }), 500
