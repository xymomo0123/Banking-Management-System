# 存贷款管理系统

## 项目简介
存贷款管理系统（Deposit & Loan Management System，简称 DLMS）
是一个基于 Flask 开发的金融业务管理平台，
用于处理客户存款、贷款申请、审批、还款等核心业务流程，支持多角色权限管理（客户、柜员、审计员、管理员）。

## 核心功能
1. 多角色权限管理
   + 客户：管理个人信息、查看账户情况、存款/取款、查看银行流水、申请贷款、查看贷款信息
   + 柜员：筛选目标客户（查看用户信息）、推荐贷款项目、跟进还款
   + 审计员：查询客户征信、审核贷款
   + 管理员：管理贷款项目、设置贷款优惠、查看申请记录
2. 贷款业务流程
   + 客户在线提交贷款申请
   + 柜员初审 → 审计员审批 → 系统自动放款 
   + 每月自动还款（支持等额本息 / 等额本金） 
   + 贷款合同自动生成（PDF 格式） 
   + 贷款历史记录查询与统计
   + 信用卡及贷款均支持提前还款
3. 自动化任务
   + 每月自动根据还款计划还款扣款
   + 信用卡账单自动生成
   + 信用卡自动还款
   + 信用卡罚息计算（还款日之前为免息期）

## 项目架构

### 目录结构

```text
backend/
├── __init__.py                  
├── app.py                       # 应用入口，初始化 Flask 实例并注册路由
├── config.py                    # 配置文件，管理数据库、日志等全局配置
├── deposit_loan_system.sql      # 数据库初始化 SQL 脚本
└── DLMS/                        # 核心业务模块（Deposit & Loan Management System）
    ├── __init__.py              
    ├── common/                  # 通用工具与组件
    │   ├── __init__.py
    │   ├── decorators.py        # 装饰器集合（如权限校验、日志记录）
    │   ├── pdf_generator.py     # PDF 生成工具（如贷款合同生成）
    │   └── Songti.ttc           
    ├── core/                    
    │   └── scheduler.py         # 定时任务调度器（如自动还款、账单生成）
    ├── logs/                    # 日志文件目录
    ├── models/                  # 数据模型定义
    │   └── user.py              # 用户相关数据模型
    ├── utils/                   # 工具函数集合
    │   ├── auto_repay_monthly.py# 每月自动还款逻辑
    │   ├── cache.py             # 缓存工具
    │   ├── check_disc.py        # 折扣/优惠检查逻辑
    │   ├── credit_card_task.py  # 信用卡相关定时任务
    │   ├── customer_task.py     # 客户相关定时任务
    │   ├── db.py                # 数据库操作工具
    │   └── logger.py            # 日志配置
    └── views/                   # 视图层（API 路由）
        ├── __init__.py
        ├── accounts.py          # 账户管理相关 API
        ├── admin.py             # 管理员权限 API
        ├── auditor.py           # 审计员权限 API
        ├── auth.py              # 认证与授权 API（登录、注册、Token 管理）
        ├── clerk.py             # 柜员权限 API
        ├── credit_card.py       # 信用卡相关 API
        ├── customer.py          # 客户权限 API
        ├── loan_applications.py # 贷款申请相关 API
        ├── loan_history.py      # 贷款历史记录 API
        └── profile.py           # 用户资料管理 API
```

## 技术栈

- **后端框架**：Flask 2.x
- **数据库**：MySQL 5.7.24+ / 8.x（推荐 8.x）
- **ORM**：SQLAlchemy 2.x
- **认证授权**：JWT (JSON Web Token)
- **定时任务**：APScheduler
- **文档生成**：ReportLab (PDF 合同生成)
- **依赖管理**：pip + requirements.txt

## 安装步骤
   
1. 克隆代码库
    ```
   git clone git@github.com:Spinning-cat/DLMS.git
   cd DLMS
   ```
2. 安装依赖
    ```
   # 推荐使用虚拟环境
   python -m venv venv
   # 激活虚拟环境
   source venv/bin/activate  # macOS/Linux
   # 或
   venv\Scripts\activate     # Windows
   # 安装依赖
   pip install -r backend/requirements.txt  # Windows需要更改路径反斜杠
   ```
3. 数据库构建 \
   将`deposit_loan_system.sql`直接导入数据库即可构建

## 运行程序
1. 后端
   ```shell
   # 在 backend/DLMS 目录
   python app.py
   ```
2. 前端
   ```shell
    npm init vue@latest # 创建新的 Vue.js 项目 
    # features: Router (SPA development), Pinia (state management), ESLint (error prevention), Prettier (code formatting)
    # experimental features: none
    # Skip all example code and start with a blank Vue project?  Yes

    cd vue-project     # 进入项目目录
    npm install        # - 读取 package.json 中的依赖列表 下载所有必需的包到 node_modules 目录
    npm run format
    npm run dev        # 启动开发服务器
   ```

## .env 配置

```text
DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = ""
DB_NAME = "deposit_loan_system"
DB_CHARSET = "utf8mb4"

# JWT 配置
JWT_SECRET_KEY="DLMS-secret-key"  # 用于生成 JWT

# Redis 配置
REDIS_HOST = "127.0.0.1"
REDIS_PORT = 6379
REDIS_PASSWORD = ""
REDIS_DB = 0
REDIS_CHARSET = "utf-8"
```
