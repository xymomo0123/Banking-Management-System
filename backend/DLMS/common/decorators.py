import json

from flask import jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from functools import wraps

from ..models.user import User
from ..utils.db import DB


# 保护接口
def admin_required(func):
    """验证管理员权限的装饰器"""

    @wraps(func)
    @jwt_required()
    def wrapper(*args, **kwargs):
        identity = get_jwt_identity()  # 获取JWT载荷
        identity_dict = json.loads(identity)
        role = identity_dict["role"]
        username = identity_dict["username"]

        if role != "admin":
            return jsonify({"error": "无访问权限，仅管理员可访问"}), 403

        print(f"当前用户: {username}, 角色: {role}")
        return func(*args, **kwargs)

    return wrapper


def auditor_required(func):
    """验证审核员权限的装饰器"""

    @wraps(func)
    @jwt_required()
    def wrapper(*args, **kwargs):
        identity = get_jwt_identity()
        identity_dict = json.loads(identity)
        role = identity_dict["role"]
        username = identity_dict["username"]
        user_id = identity_dict["user_id"]

        user = User.get_by_username(username)

        if role != "auditor":
            return jsonify({"error": "无访问权限，仅审核员可访问"}), 403

        auditor = DB.fetch_one("SELECT auditor_id, user_id FROM auditors WHERE user_id = %s", (user_id,))

        kwargs["_current_user"] = user
        kwargs["_current_auditor"] = auditor
        return func(*args, **kwargs)

    return wrapper


def clerk_required(func):
    """验证营业员权限的装饰器"""

    @wraps(func)
    @jwt_required()
    def wrapper(*args, **kwargs):
        identity = get_jwt_identity()
        identity_dict = json.loads(identity)
        role = identity_dict["role"]
        username = identity_dict["username"]
        user_id = identity_dict["user_id"]

        user = User.get_by_username(username)

        if role != "clerk":
            return jsonify({"error": "无访问权限，仅营业员可访问"}), 403

        clerk = DB.fetch_one("SELECT clerk_id, user_id FROM clerks WHERE user_id = %s", (user_id,))
        print(clerk)
        kwargs["_current_user"] = user
        kwargs["_current_clerk"] = clerk
        return func(*args, **kwargs)

    return wrapper


def customer_required(func):
    """确保请求来自 role=customer，并返回绑定的 customer record"""

    @wraps(func)
    @jwt_required()
    def wrapper(*args, **kwargs):
        identity = get_jwt_identity()
        if not isinstance(identity, dict):
            try:
                identity = json.loads(identity)
            except Exception:
                return jsonify({"error": "身份信息格式错误"}), 401

        role = identity.get("role")
        username = identity.get("username")

        if role != "customer":
            return jsonify({"error": "无访问权限，仅客户可访问"}), 403

        # 检测 user 是否存在
        user = User.get_by_username(username)
        if not user:
            return jsonify({"error": "用户不存在"}), 404

        identity = get_jwt_identity()
        data = json.loads(identity)
        user_id = data["user_id"]
        kwargs["_user_id"] = user_id

        cust = DB.fetch_one("SELECT * FROM customers WHERE user_id = %s", (user_id,))

        # 把 customer info 注入到 flask g via kwargs
        kwargs["_current_user"] = user
        kwargs["_current_customer"] = cust
        return func(*args, **kwargs)

    return wrapper
