import hashlib
import hmac
import secrets
from ..utils.db import DB


class User:
    TABLE = "users"  # 数据库用户表

    def __init__(self, id=None, username=None, password_hash=None, role="customer", salt=None):
        self.id = id                                # 数据库自增
        self.username = username                    # 用户自定义
        self.password_hash = password_hash          # 存储加密的密码
        self.role = role                            # 用户自定义
        self.salt = salt or secrets.token_hex(32)   # 64 字符的随机字符串（每个用户分配随机 salt）

    def hash_password(self, password, salt=None):
        """
        使用 SHA256 + 盐对密码加密
        相同密码，不同 salt，不同 hash
        """
        if salt:
            return hmac.new(salt.encode(), password.encode(), hashlib.sha256).hexdigest()
        return hmac.new(self.salt.encode(), password.encode(), hashlib.sha256).hexdigest()

    def set_password(self, password):
        self.password_hash = self.hash_password(password)

    def check_password(self, password):
        # 直接从数据库获取最新的 password_hash 和 salt 进行验证
        sql = f"SELECT password_hash, salt FROM {self.TABLE} WHERE username=%s"
        data = DB.fetch_one(sql, (self.username,))
        if not data:
            return False
        stored_hash = data["password_hash"]
        salt = data["salt"]
        return stored_hash == self.hash_password(password, salt)

    @classmethod
    def get_by_username(cls, username):
        """从数据库查询用户"""
        sql = f"SELECT * FROM {cls.TABLE} WHERE username=%s"  # username 是 UNIQUE 的
        data = DB.fetch_one(sql, (username,))  # 拿一行信息
        if data:
            return cls(
                id=data["user_id"],
                username=data["username"],
                password_hash=data["password_hash"],
                role=data.get("role", "customer"),
                salt=data["salt"]  # 将 salt 赋值给 User 对象
            )
        return None

    def save(self):
        """插入新用户"""
        sql = f"INSERT INTO {self.TABLE} (username, password_hash, role, salt) VALUES (%s, %s, %s, %s)"
        self.id = DB.execute(sql, (self.username, self.password_hash, self.role, self.salt))
        return self.id  # return 新用户id(user_id)
