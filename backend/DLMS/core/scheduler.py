# utils/scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.executors.pool import ThreadPoolExecutor
from ..utils.auto_repay_monthly import auto_repay_monthly
from ..utils.credit_card_task import (
    batch_calculate_penalty,  # 罚息计算（每日00:30）
    auto_repay_credit_card,  # 信用卡还款（每日8:00/16:00）
    generate_credit_card_bills  # 账单生成（每日00:00）
)
from ..utils.logger import auto_repay_logger

# 初始化调度器
executors = {'default': ThreadPoolExecutor(20)}
scheduler = BackgroundScheduler(executors=executors, timezone="Asia/Shanghai")


def start_scheduler():
    """启动定时任务（改为每日执行，动态筛选账单日/还款日）"""
    # 1. 原有月供扣款任务（每天7:00）
    scheduler.add_job(
        func=auto_repay_monthly,
        trigger="cron",
        hour=7,
        minute=0,
        id="auto_repay_monthly",
        replace_existing=True
    )
    auto_repay_logger.info("已注册：月供扣款任务（每天7:00）")

    # 2. 信用卡账单生成（每日00:00执行，内部筛选当日账单日的卡）
    scheduler.add_job(
        func=generate_credit_card_bills,
        trigger="cron",
        hour=0,  # 移除day参数，改为每日执行
        minute=0,
        id="generate_credit_card_bills",
        replace_existing=True
    )
    auto_repay_logger.info("已注册：信用卡账单生成任务（每日00:00）")

    # 3. 信用卡自动还款（每日8:00/16:00执行，内部筛选当日还款日的卡）
    scheduler.add_job(
        func=auto_repay_credit_card,
        trigger="cron",
        hour='8,16',  # 每日两次执行，内部筛选当日还款日的卡
        minute=0,
        id="auto_repay_credit_card",
        replace_existing=True
    )
    auto_repay_logger.info("已注册：信用卡自动还款任务（每日8:00/16:00）")

    # 4. 信用卡罚息计算（每天00:30）
    scheduler.add_job(
        func=batch_calculate_penalty,
        trigger="cron",
        hour=0,
        minute=30,
        id="batch_calculate_penalty",
        replace_existing=True
    )
    auto_repay_logger.info("已注册：信用卡罚息计算任务（每天00:30）")

    # 启动调度器
    scheduler.start()
    auto_repay_logger.info("定时任务调度器已启动：所有任务已注册")


def shutdown_scheduler():
    """停止调度器"""
    scheduler.shutdown()
    auto_repay_logger.info("定时任务调度器已停止")
