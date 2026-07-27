from backend import create_app
from DLMS.core.scheduler import start_scheduler, shutdown_scheduler
import atexit  # 用于注册退出钩子

app = create_app()
# 启动定时任务
start_scheduler()
# 注册退出钩子，项目关闭时停止调度器
atexit.register(shutdown_scheduler)

if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5050)
