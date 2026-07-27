import json

from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from ..models.user import User
from ..utils.db import DB
from ..utils.cache import (
    incr_counter, get_counter, reset_counter,  # 计数器功能
    set_cache, get_cache, delete_cache,  # 缓存功能
    acquire_lock, release_lock
)

auth_bp = Blueprint("auth", __name__)

# 登录失败次数限制配置
LOGIN_FAIL_LIMIT = 5  # 允许的最大失败次数
LOGIN_FAIL_EXPIRE = 60  # 失败次数计数过期时间（秒），1 min
USER_CACHE_EXPIRE = 3600 * 24  # 用户信息缓存过期时间（秒），1天


@auth_bp.route("/register", methods=['POST'])
def register():
    """
    用户注册
    - 输入用户名、密码
    - 选择角色（customer, clerk, aditor, admin）
    Returns:
         Response: JSON响应
            - 如果参数不完整: {"error": "请填写完整的用户名和密码"}, 400状态码
            - 如果用户名存在: {"error": "用户已存在"}, 400状态码
            - 注册成功: {"message": "注册成功"}
    """
    data = request.json  # 用 json post
    username = data.get("username")
    pwd = data.get("password")
    role = data.get("role", "customer")  # default:customer

    # 添加参数验证
    if not username or not pwd:
        return jsonify({"error": "请填写完整的用户名和密码"}), 400

    # 使用分布式锁防止重复注册（可选，高并发场景建议使用）
    lock_id = acquire_lock(f"register_lock:{username}", expire=10)
    if not lock_id:
        return jsonify({"error": "请勿重复提交注册请求"}), 400

    try:
        if User.get_by_username(username):  # 如果用户存在，会返回一个对象
            return jsonify({"error": "用户已存在"}), 400

        user = User(username=username, role=role)
        user.set_password(pwd)
        user.save()

        insert_sql = "INSERT INTO {} (user_id) VALUES (%s)"

        if role == "clerk":
            sql = insert_sql.format("clerks")
            DB.execute(sql, (user.id,))

        elif role == "auditor":
            sql = insert_sql.format("auditors")
            DB.execute(sql, (user.id,))

        elif role == "admin":
            existing_admin = DB.fetch_one("SELECT 1 FROM admins LIMIT 1")
            if existing_admin:
                raise ValueError("管理员账户已存在")
            sql = insert_sql.format("admins")
            DB.execute(sql, (user.id,))

        return jsonify({"message": "注册成功"})
    finally:
        # 释放锁
        release_lock(f"register_lock:{username}", lock_id)


@auth_bp.route("/login", methods=['POST'])
def login():
    """
    用户登陆
    Returns:
        Response: JSON响应
            - 成功: {"token": "jwt_token", "role": "user_role"}
            - 失败: {"error": "用户名或密码错误"}, 401状态码
            - 失败次数过多: {"error": "登录失败次数过多，请1分钟后再试"}, 403状态码
    """
    data = request.json
    username = data.get("username")
    pwd = data.get("password")

    # 1. 检查登录失败次数
    fail_count = get_counter(f"login_fail:{username}")
    if fail_count >= LOGIN_FAIL_LIMIT:
        return jsonify({"error": "登录失败次数过多，请1分钟后再试"}), 403

    # 2. 尝试从缓存获取用户信息，减少数据库查询
    cached_user = get_cache(f"user:{username}")
    user = None

    if cached_user:
        # 缓存命中，从缓存中恢复用户对象
        user = User(
            id=cached_user["id"],
            username=cached_user["username"],
            role=cached_user["role"],
            password_hash=cached_user["password_hash"]
        )
    else:
        # 缓存未命中，从数据库查询
        user = User.get_by_username(username)
        if user:
            # 将用户信息存入缓存
            user_info = {
                "id": user.id,
                "username": user.username,
                "role": user.role,
                "password_hash": user.password_hash
            }
            set_cache(f"user:{username}", user_info, expire=USER_CACHE_EXPIRE)

    # 3. 验证用户和密码
    if not user or not user.check_password(pwd):
        # 登录失败，递增失败次数
        incr_counter(f"login_fail:{username}", expire=LOGIN_FAIL_EXPIRE)
        remaining = LOGIN_FAIL_LIMIT - get_counter(f"login_fail:{username}")
        return jsonify({
            "error": "用户名或密码错误",
            "remaining_attempts": max(0, remaining)
        }), 401

    # 4. 登录成功，重置失败次数
    reset_counter(f"login_fail:{username}")

    # 5. 生成JWT token
    identity = {"user_id": user.id, "username": user.username, "role": user.role}
    token = create_access_token(identity=json.dumps(identity))
    return jsonify({
        "user_id": user.id,
        "username": username,
        "role": user.role,
        "token": token
    })


@auth_bp.post("/change_password")
@jwt_required()
def change_password():
    """ 记得密码，修改密码"""
    data = request.get_json()
    old_password = data.get("old_password")
    new_password = data.get("new_password")

    if not old_password or not new_password:
        return jsonify({"error": "请填写完整信息"}), 400

    identity = get_jwt_identity()
    identity_dict = json.loads(identity)
    user_id = identity_dict["user_id"]
    username = identity_dict["username"]

    # 从数据库获取用户信息，确保获取完整的用户数据（包括 salt）
    user = User.get_by_username(username)
    if not user:
        return jsonify({"error": "用户不存在"}), 404

    # 检查旧密码
    if not user.check_password(old_password):
        return jsonify({"error": "旧密码错误"}), 401

    # 更新密码（这会生成新的密码哈希，但使用的是用户原来的 salt）
    user.set_password(new_password)

    # 更新数据库中的密码哈希
    DB.execute(
        "UPDATE users SET password_hash=%s WHERE user_id=%s",
        (user.password_hash, user_id)
    )

    # 更新缓存中的用户信息
    user_info = {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "password_hash": user.password_hash,
        "salt": user.salt  # 确保缓存中包含 salt
    }
    set_cache(f"user:{username}", user_info, expire=USER_CACHE_EXPIRE)

    return jsonify({"message": "密码修改成功"}), 200
