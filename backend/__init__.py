from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from DLMS.views.auth import auth_bp
from DLMS.views.admin import admin_bp
from DLMS.views.customer import customer_bp
from DLMS.views.clerk import clerk_bp
from DLMS.views.auditor import auditor_bp

from .config import Config
from DLMS.utils.db import init_db


def create_app():
    app = Flask(__name__)
    CORS(app)  # 允许跨域请求

    # 加载配置
    app.config.from_object(Config)
    app.json.sort_keys = False

    # 初始化数据库
    init_db(app)

    # 初始化 JWT
    jwt = JWTManager(app)

    # 注册蓝图
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(customer_bp, url_prefix="/api/customer")
    app.register_blueprint(clerk_bp, url_prefix="/api/clerk")
    app.register_blueprint(auditor_bp, url_prefix="/api/auditor")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    return app
