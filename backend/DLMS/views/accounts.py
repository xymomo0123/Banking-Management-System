import random
import string

from flask import request, jsonify

from .customer import customer_bp
from ..common.decorators import customer_required
from ..utils.cache import get_cache, set_cache, delete_cache, get_account_cache_key
from ..utils.db import DB
from ..utils.customer_task import money_to_decimal, add_transaction_and_update_balance


@customer_bp.get("/accounts")
@customer_required
def get_customer_accounts(_current_user=None, _current_customer=None, **kwargs):
    """
    通用查询 + 还款场景适配
    - 通用场景：返回完整账户信息
    - 还款场景：返回脱敏卡号、余额等还款所需字段
    """
    try:
        # 前端传 repayable=true 表示还款场景
        is_repayable = request.args.get("repayable", "false").lower() == "true"
        customer_id = _current_customer["customer_id"]

        # 生成缓存键
        is_repayable_str = "true" if is_repayable else "false"
        cache_key = f"dlms:customer_accounts:{customer_id}:{is_repayable_str}"

        # 尝试从缓存获取数据
        cached_data = get_cache(cache_key)
        if cached_data:
            return jsonify(cached_data), 200

        # 查询当前客户的所有账户
        accounts = DB.fetch_all("""
            SELECT account_id, card_number, bank_name, account_name,
                   deposit_balance, loan_balance, account_type, created_at,
                   account_status, status_update_time
            FROM accounts
            WHERE customer_id = %s
        """, (customer_id,))

        if not accounts:
            response = {
                "code": 200,
                "data": []
            }
            # 写入缓存，有效期5分钟
            set_cache(cache_key, response, expire=300)
            return jsonify(response), 200

        if is_repayable:
            # 还款场景：返回脱敏、精简的字段
            formatted_accounts = []
            for acc in accounts:
                card_number = acc["card_number"]
                # 卡号脱敏：保留后4位，其余用*代替
                masked_card = f"**** **** **** {card_number[-4:]}" if len(card_number) >= 4 else card_number
                formatted_accounts.append({
                    "account_id": acc["account_id"],
                    "card_number": masked_card,  # 脱敏展示
                    "bank_name": acc["bank_name"],
                    "deposit_balance": float(acc["deposit_balance"]),  # 还款需看存款余额
                    "original_card": card_number,  # 后端内部用
                    "account_status": acc["account_status"],  # 账户状态
                    "is_available": acc["account_status"] == "Normal"  # 是否可用
                })
            response = {
                "code": 200,
                "data": formatted_accounts
            }
        else:
            # 返回完整账户信息
            formatted_accounts = []
            for acc in accounts:
                # 安全的日期格式化
                created_at_str = None
                if acc["created_at"]:
                    try:
                        created_at_str = acc["created_at"].strftime("%Y-%m-%d %H:%M:%S")
                    except Exception as e:
                        print(f"日期格式化失败: {e}")

                # 安全的状态更新时间格式化
                status_update_time_str = None
                if acc["status_update_time"]:
                    try:
                        status_update_time_str = acc["status_update_time"].strftime("%Y-%m-%d %H:%M:%S")
                    except Exception as e:
                        print(f"状态更新时间格式化失败: {e}")

                formatted_accounts.append({
                    "account_id": acc["account_id"],
                    "card_number": acc["card_number"],
                    "bank_name": acc["bank_name"],
                    "account_name": acc["account_name"],
                    "deposit_balance": float(acc["deposit_balance"]),
                    "loan_balance": float(acc["loan_balance"]),
                    "account_type": acc["account_type"],
                    "created_at": created_at_str,
                    "account_status": acc["account_status"],
                    "status_update_time": status_update_time_str
                })
            response = {
                "code": 200,
                "data": formatted_accounts
            }

        # 写入缓存，有效期5分钟
        set_cache(cache_key, response, expire=300)

        return jsonify(response), 200

    except Exception as e:
        print(f"查询账户列表失败：{str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "code": 500,
            "message": f"查询账户失败：{str(e)}"
        }), 500


@customer_bp.route("/accounts/create", methods=["POST"])
@customer_required
def create_account(_current_user=None, _current_customer=None, **kwargs):
    """
    客户创建个人账户（适配新accounts表结构）
    请求JSON:
    {
      "bank_name": "中国工商银行",    # 必填：开户行名称
      "account_name": "张三",       # 必填：账户名（与客户姓名一致）
      "account_type": "I",          # 必填：账户类型（I/II）
      "deposit_balance": 0.0        # 可选：初始存款（默认0，≥0）
    }
    """
    customer_name = _current_customer.get("name", "").strip()
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        bank_name = data.get("bank_name", "").strip()
        account_name = data.get("account_name", "").strip()
        account_type = data.get("account_type", "").strip().upper()
        deposit_balance = money_to_decimal(data.get("deposit_balance", 0.0))
        # 校验
        if not bank_name:
            return jsonify({"error": "开户行名称不能为空"}), 400
        if not account_name:
            return jsonify({"error": "账户名不能为空"}), 400

        # 校验账户类型（仅支持I/II）
        if account_type not in ["I", "II"]:
            return jsonify({"error": "账户类型仅支持I或II"}), 400

        if deposit_balance is None or deposit_balance < 0:
            return jsonify({"error": "初始存款必须为非负数"}), 400

        if account_name != customer_name:
            return jsonify({
                "error": f"账户名必须与客户姓名一致！客户姓名：{customer_name}，当前填写：{account_name}"
            }), 400

        # 获取当前客户ID
        cust_id = _current_customer["customer_id"]

        # 限制每个客户在同一家银行只能创建1张I类卡
        if account_type == "I":
            # 查询该客户在指定银行是否已存在I类卡
            existing_i_account = DB.fetch_one(
                """SELECT 1 FROM accounts 
                   WHERE customer_id = %s AND bank_name = %s AND account_type = 'I'""",
                (cust_id, bank_name)
            )
            if existing_i_account:
                return jsonify({
                    "error": f"您在{bank_name}已拥有I类卡，每个客户在同一家银行只能创建1张I类卡"
                }), 400

        # 生成唯一银行卡号（16位随机数）
        # 保证 card_number 唯一
        while True:
            card_number = ''.join(random.choices(string.digits, k=16))
            # 唯一性检查
            exists = DB.fetch_one(
                "SELECT 1 FROM accounts WHERE card_number = %s",
                (card_number,)
            )
            if not exists:
                break

        # 数据库操作
        insert_sql = """
            INSERT INTO accounts (
                customer_id, card_number, bank_name, account_name,
                deposit_balance, loan_balance, account_type
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        DB.execute(
            insert_sql,
            (
                cust_id,
                card_number,
                bank_name,
                account_name,
                0.00,  # 初始存款写入0.00，后续会根据流水加
                0.00,  # 初始贷款余额为0
                account_type
            )
        )

        # 获取新建账户ID并返回结果
        new_account = DB.fetch_one(
            "SELECT * FROM accounts WHERE card_number = %s",
            (card_number,)
        )

        # 7. 若有初始存款，生成存款交易记录
        if deposit_balance > 0:
            add_transaction_and_update_balance(
                account_id=new_account["account_id"],
                tx_type="Deposit",
                amount=deposit_balance
            )

        # 使用封装的函数生成缓存键
        cache_key_true = get_account_cache_key(cust_id, True)
        cache_key_false = get_account_cache_key(cust_id, False)
        delete_cache(cache_key_true)
        delete_cache(cache_key_false)

        return jsonify({
            "message": "账户创建成功",
            "account_info": {
                "account_id": new_account["account_id"],
                "card_number": new_account["card_number"],
                "bank_name": new_account["bank_name"],
                "account_name": new_account["account_name"],
                "account_type": new_account["account_type"],
                "deposit_balance": float(new_account["deposit_balance"]),
                "loan_balance": float(new_account["loan_balance"])
            }
        }), 201

    except Exception as e:
        print(f"创建账户失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.route("/accounts/<int:account_id>/close", methods=["POST"])
@customer_required
def close_account(account_id, _current_user=None, _current_customer=None, **kwargs):
    """
    客户关闭账户（软删除：将状态改为Closed）
    前置条件：
    1. 账户必须存在且属于当前客户
    2. 账户状态必须为Normal
    3. 存款余额必须为0
    4. 贷款余额必须为0
    """
    try:
        # 获取当前客户ID
        customer_id = _current_customer["customer_id"]

        # 1. 验证账户是否存在且属于当前客户
        account = DB.fetch_one(
            """SELECT account_status, deposit_balance, loan_balance 
               FROM accounts 
               WHERE account_id = %s AND customer_id = %s""",
            (account_id, customer_id)
        )

        if not account:
            return jsonify({"error": "账户不存在或不属于当前客户"}), 404

        # 2. 验证账户状态是否为Normal
        if account["account_status"] != "Normal":
            return jsonify({"error": f"账户当前状态为{account['account_status']}，无法关闭"}), 400

        # 3. 验证存款余额是否为0
        if float(account["deposit_balance"]) != 0:
            return jsonify({"error": f"账户存款余额为{float(account['deposit_balance'])}，请先清空余额"}), 400

        # 4. 验证贷款余额是否为0
        if float(account["loan_balance"]) != 0:
            return jsonify({"error": f"账户贷款余额为{float(account['loan_balance'])}，请先还清贷款"}), 400

        # 5. 更新账户状态为Closed
        DB.execute(
            """UPDATE accounts 
               SET account_status = 'Closed', status_update_time = CURRENT_TIMESTAMP
               WHERE account_id = %s AND customer_id = %s""",
            (account_id, customer_id)
        )

        # 6. 清除相关缓存，确保数据一致性
        cust_id = _current_customer["customer_id"]
        # 使用封装的函数生成缓存键
        cache_key_true = get_account_cache_key(cust_id, True)
        cache_key_false = get_account_cache_key(cust_id, False)
        delete_cache(cache_key_true)
        delete_cache(cache_key_false)

        return jsonify({"message": "账户关闭成功"}), 200

    except Exception as e:
        print(f"关闭账户失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.route("/accounts/<int:account_id>/deposit", methods=["POST"])
@customer_required
def deposit(account_id, _current_user=None, _current_customer=None, **kwargs):
    """存款（向 account 添加正金额）post: amount"""
    try:
        data = request.get_json()
        amount = money_to_decimal(data.get("amount")) if data else None
        if amount is None or amount <= 0:
            return jsonify({"error": "无效金额"}), 400

        # 验证账户属于当前客户
        acc = DB.fetch_one("SELECT * FROM accounts WHERE account_id = %s AND customer_id = %s",
                           (account_id, _current_customer["customer_id"]))
        if not acc:
            return jsonify({"error": "账户不存在或不属于当前客户"}), 404

        res = add_transaction_and_update_balance(account_id, "Deposit", amount)

        # 清除相关缓存，确保数据一致性
        cust_id = _current_customer["customer_id"]
        # 使用封装的函数生成缓存键
        cache_key_true = get_account_cache_key(cust_id, True)
        cache_key_false = get_account_cache_key(cust_id, False)
        delete_cache(cache_key_true)
        delete_cache(cache_key_false)

        return jsonify({"message": "存款成功", "balances": res}), 200
    except Exception as e:
        print(f"存款失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": "服务器错误"}), 500


@customer_bp.route("/accounts/<int:account_id>/withdraw", methods=["POST"])
@customer_required
def withdraw(account_id, _current_user=None, _current_customer=None, **kwargs):
    """取款 post:amount"""
    try:
        data = request.get_json()
        amount = money_to_decimal(data.get("amount")) if data else None
        if amount is None or amount <= 0:
            return jsonify({"error": "无效金额"}), 400

        acc = DB.fetch_one("SELECT * FROM accounts WHERE account_id = %s AND customer_id = %s",
                           (account_id, _current_customer["customer_id"]))
        if not acc:
            return jsonify({"error": "账户不存在或不属于当前客户"}), 404

        # 检查余额
        if float(acc["deposit_balance"]) < amount:
            return jsonify({"error": "余额不足"}), 400

        res = add_transaction_and_update_balance(account_id, "Withdrawal", amount)

        # 清除相关缓存，确保数据一致性
        cust_id = _current_customer["customer_id"]
        # 使用封装的函数生成缓存键
        cache_key_true = get_account_cache_key(cust_id, True)
        cache_key_false = get_account_cache_key(cust_id, False)
        delete_cache(cache_key_true)
        delete_cache(cache_key_false)

        return jsonify({"message": "取款成功", "balances": res}), 200
    except Exception as e:
        print(f"取款失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": "服务器错误"}), 500
