import redis
from backend.config import Config
import json
import time

# Redis 连接池配置
POOL = redis.ConnectionPool(
    host=Config.REDIS_HOST,
    port=Config.REDIS_PORT,
    password=Config.REDIS_PASSWORD,
    db=Config.REDIS_DB,
    encoding=Config.REDIS_CHARSET,
    decode_responses=True,
    max_connections=100,
)


def get_redis_conn():
    """获取 Redis 连接（从连接池）"""
    return redis.Redis(connection_pool=POOL)


# ========================== 缓存操作 ==========================

def set_cache(key, value, expire=None):
    """
    设置缓存
    :param key: 缓存键
    :param value: 缓存值（支持字典、列表等复杂类型，自动序列化为 JSON）
    :param expire: 过期时间（秒），None 表示永不过期
    :return: 是否成功
    """
    conn = get_redis_conn()
    if isinstance(value, (dict, list)):
        value = json.dumps(value)
    return conn.set(key, value, ex=expire)


def get_cache(key):
    """
    获取缓存
    :param key: 缓存键
    :return: 缓存值（自动反序列化为原类型），不存在返回 None
    """
    conn = get_redis_conn()
    value = conn.get(key)
    if value:
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return None


def get_account_cache_key(customer_id, is_repayable):
    """生成账户列表的缓存键"""
    is_repayable_str = "true" if is_repayable else "false"
    return f"dlms:customer_accounts:{customer_id}:{is_repayable_str}"


def delete_cache(key):
    """
    删除缓存
    :param key: 缓存键
    :return: 删除的键数量
    """
    conn = get_redis_conn()
    deleted_count = conn.delete(key)
    return deleted_count > 0


def exists_cache(key):
    """
    检查缓存是否存在
    :param key: 缓存键
    :return: 是否存在
    """
    conn = get_redis_conn()
    return conn.exists(key)


# ========================== 队列操作 ==========================

def push_queue(queue_name, value):
    """
    向队列添加元素（左侧入队）
    :param queue_name: 队列名称
    :param value: 队列元素（支持复杂类型，自动序列化为 JSON）
    :return: 入队后队列长度
    """
    conn = get_redis_conn()
    if isinstance(value, (dict, list)):
        value = json.dumps(value)
    return conn.lpush(queue_name, value)


def pop_queue(queue_name, timeout=0):
    """
    从队列获取元素（右侧出队，支持阻塞）
    :param queue_name: 队列名称
    :param timeout: 阻塞超时时间（秒），0 表示无限等待
    :return: 队列元素（自动反序列化为原类型），超时返回 None
    """
    conn = get_redis_conn()
    value = conn.brpop(queue_name, timeout=timeout)
    if value:
        value = value[1]  # brpop 返回 (queue_name, value)
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return None


def get_queue_length(queue_name):
    """
    获取队列长度
    :param queue_name: 队列名称
    :return: 队列长度
    """
    conn = get_redis_conn()
    return conn.llen(queue_name)


# ========================== 分布式锁 ==========================

def acquire_lock(lock_name, expire=10):
    """
    获取分布式锁
    :param lock_name: 锁名称
    :param expire: 锁过期时间（秒），防止死锁
    :return: 锁标识（用于释放锁），获取失败返回 None
    """
    conn = get_redis_conn()
    lock_id = str(time.time())  # 简单使用时间戳作为锁标识
    # 使用 SETNX 命令尝试获取锁，同时设置过期时间
    if conn.setnx(lock_name, lock_id):
        conn.expire(lock_name, expire)
        return lock_id
    return None


def release_lock(lock_name, lock_id):
    """
    释放分布式锁
    :param lock_name: 锁名称
    :param lock_id: 锁标识（必须与获取时一致）
    :return: 是否成功释放
    """
    conn = get_redis_conn()
    current_lock_id = conn.get(lock_name)
    if current_lock_id == lock_id:
        return conn.delete(lock_name) > 0
    return False


# ========================== 计数器 ==========================

def incr_counter(key, amount=1, expire=None):
    """
    递增计数器
    :param key: 计数器键
    :param amount: 递增数量
    :param expire: 过期时间（秒），None 表示永不过期
    :return: 递增后的值
    """
    conn = get_redis_conn()
    result = conn.incrby(key, amount)
    if expire:
        conn.expire(key, expire)
    return result


def get_counter(key):
    """
    获取计数器值
    :param key: 计数器键
    :return: 计数器值（整数），不存在返回 0
    """
    conn = get_redis_conn()
    value = conn.get(key)
    return int(value) if value else 0


def reset_counter(key):
    """
    重置计数器
    :param key: 计数器键
    :return: 是否成功
    """
    conn = get_redis_conn()
    return conn.delete(key) > 0
