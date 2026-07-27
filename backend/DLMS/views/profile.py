from datetime import datetime, date
from decimal import Decimal

from flask import jsonify, request

from ..common.decorators import customer_required
from .customer import customer_bp
from ..utils.db import DB
from ..models.user import User


@customer_bp.get("/profile")
@customer_required
def get_profile(_user_id, **kwargs):
    """用户查看个人信息，若未完善则返回空字段"""
    # 根据 user_id 查询 customers 表
    sql = """
        SELECT customer_id, name, gender, birth_date, id_card, phone, address,
               occupation, title, employer, annual_income, employment_years,
               marital_status
        FROM customers
        WHERE user_id = %s
    """
    info = DB.fetch_one(sql, (_user_id,))

    if not info:
        # 用户未建档 → 返回空信息（不报错）
        return jsonify({
            "customer_id": None,
            "name": "",
            "gender": "",
            "birth_date": "",
            "id_card": "",
            "phone": "",
            "address": "",
            "occupation": "",
            "title": "",
            "employer": "",
            "annual_income": "",
            "employment_years": "",
            "marital_status": ""
        }), 200

    # 有数据 → 返回真实信息
    return jsonify(info), 200


@customer_bp.post("/reset_password")
@customer_required
def reset_password(_user_id, _current_customer, **kwargs):
    """忘记密码，重置密码，要求身份证和手机号非空"""
    if not _current_customer:
        return jsonify({"error": "请先完善个人信息后再重置密码"}), 400
    # 获取并校验请求参数
    data = request.get_json()
    id_card = data.get("id_card", "").strip()
    phone = data.get("phone", "").strip()
    new_password = data.get("new_password", "").strip()
    print(new_password)

    # 3. 校验必填字段（身份证 + 手机号 + 新密码）
    if not id_card or not phone or not new_password:
        return jsonify({"error": "身份证、手机号、新密码均不能为空"}), 400

    # 核心验 身份证 + user_id 匹配
    sql = """
        SELECT user_id FROM customers 
        WHERE id_card=%s AND phone=%s AND user_id=%s
    """
    rows = DB.fetch_one(sql, (id_card, phone, _user_id))
    if not rows:
        return jsonify({"error": "身份证/手机号不匹配，或无此用户"}), 404

    import secrets
    new_salt = secrets.token_hex(32)  # 生成新盐值
    user_instance = User(id=_user_id, salt=new_salt)
    new_hash = user_instance.hash_password(new_password, new_salt)

    # 更新密码（同步更新salt，保证登录验证正常）
    DB.execute(
        "UPDATE users SET password_hash=%s, salt=%s WHERE user_id=%s",
        (new_hash, new_salt, _user_id)
    )

    return jsonify({"message": "密码重置成功"}), 200


@customer_bp.post("/verify-password")
@customer_required
def verify_password(_user_id, _current_customer, **kwargs):
    """验证密码，用于显示敏感信息"""
    # 获取请求参数
    data = request.get_json()
    password = data.get("password", "").strip()

    if not password:
        return jsonify({"error": "密码不能为空"}), 400

    sql = """
        SELECT password_hash, salt FROM users 
        WHERE user_id=%s
    """
    user_data = DB.fetch_one(sql, (_user_id,))

    if not user_data:
        return jsonify({"error": "用户不存在"}), 404

    # 验证密码
    stored_hash = user_data["password_hash"]
    salt = user_data["salt"]

    user_instance = User(id=_user_id, salt=salt)
    computed_hash = user_instance.hash_password(password, salt)

    if computed_hash == stored_hash:
        return jsonify({"success": True, "message": "密码验证成功"}), 200
    else:
        return jsonify({"success": False, "message": "密码错误"}), 401


@customer_bp.post("/profile/update")
@customer_required
def update_profile(_user_id, **kwargs):
    """用户完善/修改个人信息"""
    # 校验并过滤请求参数
    req_data = request.get_json()
    if not req_data:
        return jsonify({"code": 400, "message": "请求参数不能为空"}), 400

    # 允许更新的字段
    allowed_fields = [
        "name", "gender", "birth_date", "id_card", "phone", "address",
        "occupation", "title", "employer", "annual_income",
        "employment_years", "marital_status"
    ]
    # 过滤有效字段 + 类型/格式校验
    profile_data = {}
    for field in allowed_fields:
        if field not in req_data:
            continue
        value = req_data[field]
        # 空值跳过（保留0/False等合法值）
        if value is None or value == "":
            continue

        # 字段专属校验
        try:
            if field == "phone":
                if not value.isdigit() or len(value) != 11:
                    return jsonify({"code": 400, "message": "手机号需为11位数字"}), 400
                profile_data[field] = value

            elif field == "id_card":
                if len(value) != 18:
                    return jsonify({"code": 400, "message": "身份证号长度需为18位"}), 400
                profile_data[field] = value
            # 在字段专属校验中，为birth_date添加容错处理
            elif field == "birth_date":
                try:
                    # 尝试解析各种日期格式
                    if isinstance(value, str):
                        # 定义可能的日期格式列表
                        date_formats = [
                            "%Y-%m-%d",  # 尝试YYYY-MM-DD格式
                            "%a, %d %b %Y %H:%M:%S GMT",  # HTTP日期格式
                            "%Y-%m-%dT%H:%M:%S.%fZ",  # ISO格式带毫秒
                            "%Y-%m-%dT%H:%M:%SZ",  # ISO格式不带毫秒
                        ]

                        parsed_date = None
                        for fmt in date_formats:
                            try:
                                parsed_date = datetime.strptime(value, fmt)
                                break
                            except ValueError:
                                continue

                        if not parsed_date:
                            raise ValueError(f"无法解析日期格式: {value}")

                        # 转换为YYYY-MM-DD格式
                        profile_data[field] = parsed_date.strftime("%Y-%m-%d")
                    else:
                        profile_data[field] = value
                except Exception as e:
                    return jsonify({"code": 400, "message": f"出生日期格式错误：{str(e)}"}), 400

            elif field == "annual_income":
                profile_data[field] = Decimal(str(value))

            elif field in ["employment_years"]:
                profile_data[field] = int(value)

            else:
                # 普通字符串字段
                profile_data[field] = value

        except ValueError as e:
            return jsonify({"code": 400, "message": f"{field}格式错误：{str(e)}"}), 400

    if not profile_data:
        return jsonify({"code": 400, "message": "无有效更新字段"}), 400

    # 数据库操作
    try:
        # 检查该 user_id 是否已存在 customers 记录
        exist_sql = "SELECT customer_id FROM customers WHERE user_id = %s LIMIT 1"
        customer = DB.fetch_one(exist_sql, (_user_id,))

        if customer:
            # 存在则更新：基于 user_id 更新
            set_clause = ", ".join([f"{k}=%s" for k in profile_data.keys()])
            update_sql = f"""
                UPDATE customers 
                SET {set_clause} 
                WHERE user_id = %s
            """
            update_params = list(profile_data.values()) + [_user_id]
            affected_rows = DB.execute(update_sql, update_params, return_lastid=False)

            if affected_rows == 0:
                return jsonify({
                    "code": 400,
                    "message": "信息未更新（无字段变更或用户不存在）"
                }), 400

            return jsonify({
                "code": 200,
                "message": "个人信息更新成功",
                "data": {"user_id": _user_id}
            }), 200

        else:
            # 不存在则新增：强制校验必填字段
            required_fields = ["name", "gender", "id_card", "phone"]
            missing_fields = [f for f in required_fields if f not in profile_data]
            if missing_fields:
                return jsonify({
                    "code": 400,
                    "message": f"新增客户信息缺失必填字段：{', '.join(missing_fields)}"
                }), 400

            # 1. 新增客户记录
            cols = ["user_id"] + list(profile_data.keys())
            placeholders = ", ".join(["%s"] * len(cols))
            insert_sql = f"""
                INSERT INTO customers ({', '.join(cols)}) 
                VALUES ({placeholders})
            """
            insert_params = [_user_id] + list(profile_data.values())
            customer_id = DB.execute(insert_sql, insert_params)

            # 2. 自动创建关联的征信报告（初始负债为0）
            insert_report_sql = """
                INSERT INTO credit_reports (customer_id, total_debt, report_date)
                VALUES (%s, 0.00, %s)
            """
            DB.execute(insert_report_sql, (customer_id, date.today()))
            report_id = DB.fetch_one("SELECT LAST_INSERT_ID() as report_id")["report_id"]

            return jsonify({
                "code": 201,
                "message": "个人信息创建成功（已自动生成征信报告）",
                "data": {
                    "user_id": _user_id,
                    "customer_id": customer_id,
                    "report_id": report_id
                }
            }), 201

    except Exception as e:
        return jsonify({
            "code": 500,
            "message": f"服务器内部错误：{str(e)}"
        }), 500
