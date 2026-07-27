from dbutils.pooled_db import PooledDB
import pymysql
from pymysql import cursors
from flask_jwt_extended import jwt_required
from contextlib import contextmanager

# db.py 写数据库连接和操作
POOL = None


def init_db(app):
    from backend import Config

    global POOL
    POOL = PooledDB(  # 解决多次连接数据库造成的性能下降问题
        creator=pymysql,  # 使用的数据库驱动
        maxconnections=10,  # 连接池中最大连接数
        mincached=2,  # 初始化时创建的空闲连接数
        maxcached=5,  # 池中最多空闲连接数

        blocking=True,  # 连接池满时是否阻塞等待
        setsession=[],  # 可选的SQL命令列表（连接建立后执行）
        ping=0,  # 连接检查机制
        # 0 = 不检查
        # 1 = 请求时检查
        # 2 = 创建游标时检查
        # 4 = 执行查询时检查
        # 7 = 总是检查 (1+2+4)

        # 数据库信息
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        charset=Config.DB_CHARSET,
        db=Config.DB_NAME
    )


@contextmanager
def get_cursor(dict_cursor=True):
    """
    数据库游标上下文管理器
    自动处理连接和游标的创建与关闭
    """
    if POOL is None:
        raise RuntimeError("Database not initialized. Call init_db(app) first.")

    conn = POOL.connection()  # 1. 获取连接（相当于 __enter__ 开始）
    try:
        cursor_class = cursors.DictCursor if dict_cursor else pymysql.cursors.Cursor
        cursor = conn.cursor(cursor_class)  # 2. 创建游标
        try:
            yield cursor  # 3. 暂停执行，将游标交给 with 块使用
            conn.commit()  # 4. with 块正常结束后提交事务
        except Exception:
            conn.rollback()  # 5. with 块出现异常时回滚
            raise  # 重新抛出异常
        finally:
            cursor.close()  # 6. 无论如何都关闭游标
    finally:
        conn.close()  # 7. 无论如何都关闭连接


class DB:
    """数据库操作封装类"""

    @staticmethod
    def fetch_one(sql, params=None, dict_cursor=True):
        """查询单条记录"""
        if params is None:
            params = ()

        with get_cursor(dict_cursor) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    @staticmethod
    def fetch_all(sql, params=None, dict_cursor=True):
        """查询所有记录"""
        if params is None:
            params = ()

        with get_cursor(dict_cursor) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    @staticmethod
    def execute(sql, params=None, return_lastid=True):
        """
        插入/更新/删除
        """
        if params is None:
            params = ()

        result = None
        with get_cursor() as cursor:
            cursor.execute(sql, params)
            if return_lastid:
                result = cursor.lastrowid  # insert 返回最后一行id
            else:
                result = cursor.rowcount  # update/delete 返回影响的行数
        return result
