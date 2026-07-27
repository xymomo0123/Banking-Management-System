-- ==========================================================
-- Database: deposit_loan_system
-- Purpose: Deposit & Loan Management System
-- Notes: Designed for ~100k customers, ~10k loans, daily ~100 new loans
-- Engine/Charset: InnoDB / utf8mb4
-- ==========================================================

CREATE DATABASE IF NOT EXISTS deposit_loan_system
  DEFAULT CHARACTER SET = utf8mb4
  DEFAULT COLLATE = utf8mb4_general_ci;
USE deposit_loan_system;

-- ==========================
-- customers (clients)
-- ==========================
CREATE TABLE customers (
  customer_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNIQUE,
  name VARCHAR(120) NOT NULL,
  gender ENUM('M','F') NOT NULL, -- M/F
  birth_date DATE,
  id_card CHAR(18) NOT NULL UNIQUE, -- government id, unique and required
  phone VARCHAR(30) NOT NULL,
  address VARCHAR(300),
  occupation VARCHAR(120),
  title VARCHAR(120),
  employer VARCHAR(200),
  annual_income DECIMAL(18,2) CHECK (annual_income >= 0),
  employment_years SMALLINT UNSIGNED DEFAULT 0,
  marital_status ENUM('未婚','已婚', '离异', '丧偶') DEFAULT '未婚',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_customer_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  INDEX idx_customer_user_id ON customers(user_id),
  INDEX idx_income_employment (annual_income, employment_years),
  INDEX idx_search_basic (gender, birth_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- accounts
-- ==========================
CREATE TABLE accounts (
  account_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id BIGINT UNSIGNED NOT NULL,
  card_number VARCHAR(64) NOT NULL UNIQUE,
  bank_name VARCHAR(150) NOT NULL,
  account_name VARCHAR(150) NOT NULL,
  deposit_balance DECIMAL(18,2) NOT NULL DEFAULT 0.00,
  loan_balance DECIMAL(18,2) NOT NULL DEFAULT 0.00,
  account_type ENUM('I','II') NOT NULL,
  account_status enum('Normal','Frozen','Closed','Restricted') DEFAULT 'Normal',
  status_update_time timestamp NULL DEFAULT NULL COMMENT '状态最后更新时间';
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
--  status ENUM('Active','Closed','Frozen') DEFAULT 'Active',   考虑帐户都是 active 状态
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
  INDEX idx_customer (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- transactions (bank statements)
-- ==========================
CREATE TABLE transactions (
  transaction_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  account_id BIGINT UNSIGNED NOT NULL,
  tx_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  tx_type ENUM('Deposit','Withdrawal','LoanDisbursement','LoanPayment','Interest',
  'CreditCardUse','CreditCardRepay','CreditCardOverduePenalty') NOT NULL,
  amount DECIMAL(18,2) NOT NULL, -- deposits & loan disbursement positive, withdrawals & payments negative per spec
  account_balance DECIMAL(18,2),
  related_plan_id BIGINT UNSIGNED NULL,
  related_loan_id BIGINT UNSIGNED NULL,
  related_card_id bigint unsigned DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE CASCADE,
  FOREIGN KEY (related_plan_id) REFERENCES repayment_plans (plan_id) ON DELETE SET NULL,
  FOREIGN KEY (related_loan_id) REFERENCES loans (loan_id) ON DELETE SET NULL,
  FOREIGN KEY (related_card_id) REFERENCES credit_cards (card_id)  ON DELETE SET NULL,
  INDEX idx_account_date (account_id, tx_date),    -- 适合搜索目标人群（年收入， 就职年限）
  INDEX idx_tx_type (tx_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- loan_projects (products)
-- ==========================
CREATE TABLE loan_projects (
  project_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  project_name VARCHAR(150) NOT NULL,
  repayment_method ENUM('等额本息', '等额本金') NOT NULL DEFAULT '等额本息',
  min_amount DECIMAL(18,2) NOT NULL CHECK (min_amount >= 0),
  max_amount DECIMAL(18,2) NOT NULL,
  min_term_months SMALLINT UNSIGNED NOT NULL, -- in months
  max_term_months SMALLINT UNSIGNED NOT NULL,
  min_annual_rate DECIMAL(5,4) NOT NULL CHECK (min_annual_rate >= 0),
  max_annual_rate DECIMAL(5,4) NOT NULL,
  allow_early_repayment BOOLEAN NOT NULL DEFAULT TRUE,
  overdue_rate DECIMAL(5,4) DEFAULT 0.3,
  active BOOLEAN NOT NULL DEFAULT TRUE,        -- loan proj 可能下架，为防止cascade方便审计，设置 active
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CHECK (max_amount >= min_amount),
  CHECK (max_term_months >= min_term_months),
  CHECK (max_annual_rate >= min_annual_rate),
  INDEX idx_active (active),
  INDEX idx_amount_range (min_amount, max_amount)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贷款项目表';

-- ==========================
-- clerks (bank officers)
-- ==========================
CREATE TABLE clerks (
  clerk_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNIQUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_clerk_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  INDEX idx_clerk_user_id ON customers(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- loan_applications
-- ==========================
CREATE TABLE loan_applications (
  application_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id BIGINT UNSIGNED NOT NULL,
  project_id BIGINT UNSIGNED NOT NULL,
  applied_amount DECIMAL(18,2) NOT NULL CHECK (applied_amount > 0),
  applied_term_months SMALLINT UNSIGNED NOT NULL,
  application_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  preview_rate DECIMAL(5,4), -- preview annualized rate after discount
  status ENUM('Pending','Approved','Rejected','Cancelled') NOT NULL DEFAULT 'Pending',
  selected_policy_id BIGINT UNSIGNED NULL COMMENT '用户选择的优惠政策ID',
  clerk_id BIGINT UNSIGNED, -- who recommended / helped (nullable)  放营业员（删掉不影响）
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
  FOREIGN KEY (project_id) REFERENCES loan_projects(project_id) ON DELETE RESTRICT,
  FOREIGN KEY (clerk_id) REFERENCES clerks(clerk_id) ON DELETE SET NULL,
  CHECK (applied_term_months IN (3,6,12,24,36,48,60)),
  INDEX idx_app_customer (customer_id),
  INDEX idx_app_status_date (status, application_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- loans
-- ==========================
CREATE TABLE loans (
  loan_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT UNSIGNED NOT NULL,
  customer_id BIGINT UNSIGNED NOT NULL,
  loan_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  loan_amount DECIMAL(18,2) NOT NULL CHECK (loan_amount > 0),
  annual_rate DECIMAL(5,4) NOT NULL, -- stored as decimal fraction (e.g., 0.0535 = 5.35%)
  total_terms SMALLINT UNSIGNED NOT NULL, -- months
  monthly_due_day TINYINT UNSIGNED, -- day of month (1-28 recommended)
  overdue_rate DECIMAL(5,4) DEFAULT 0.00, -- 逾期年利率
  allow_early_repayment BOOLEAN NOT NULL DEFAULT TRUE,
  total_due DECIMAL(18,2), -- computed principal + total interest at origination
  total_paid DECIMAL(18,2) NOT NULL DEFAULT 0.00,
  paid_terms SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  is_settled BOOLEAN NOT NULL DEFAULT FALSE,
  settled_at DATETIME NULL COMMENT '贷款结清时间',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (application_id) REFERENCES loan_applications(application_id) ON DELETE RESTRICT,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
  INDEX idx_loan_customer (customer_id),
  INDEX idx_loan_date (loan_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- loans-contract
-- ==========================
CREATE TABLE loan_contracts (
  contract_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT UNSIGNED NOT NULL COMMENT '关联贷款申请ID',
  policy_id BIGINT UNSIGNED NULL COMMENT '关联优惠政策ID',
  contract_path VARCHAR(500) NOT NULL COMMENT 'PDF文件存储路径',
  contract_status ENUM('Generated','Signed','Cancelled') NOT NULL DEFAULT 'Generated' COMMENT '合同状态',
  sign_time DATETIME COMMENT '客户签署时间',
  receive_account_id BIGINT unsigned COMMENT '收款账户ID',
  auto_repay_account_id BIGINT unsigned COMMENT '自动还款账户ID',
  discount_rate DECIMAL(5,4) DEFAULT 0.0000 COMMENT '实际生效折扣率',
  original_annual_rate DECIMAL(6,4) NULL COMMENT '优惠前年化利率',
  final_annual_rate DECIMAL(6,4) NULL COMMENT '优惠后年化利率',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '合同生成时间',
  FOREIGN KEY (application_id) REFERENCES loan_applications(application_id) ON DELETE CASCADE,
  UNIQUE KEY uk_application_contract (application_id) COMMENT '一个申请对应一份合同'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贷款合同表';

-- ==========================
-- repayment_plans (per installment)
-- ==========================
CREATE TABLE repayment_plans (
  plan_id bigint unsigned NOT NULL AUTO_INCREMENT,
  loan_id bigint unsigned NOT NULL COMMENT '关联贷款ID',
  term smallint unsigned NOT NULL COMMENT '期数（第1期/第2期...）',
  due_date date NOT NULL COMMENT '本期还款日',
  principal decimal(18,2) NOT NULL COMMENT '本期应还本金',
  interest decimal(18,2) NOT NULL COMMENT '本期应还利息',
  total_due decimal(18,2) NOT NULL COMMENT '本期应还总额（本金+利息）',
  paid_principal decimal(18,2) NOT NULL DEFAULT '0.00' COMMENT '本期已还本金',
  paid_interest decimal(18,2) NOT NULL DEFAULT '0.00' COMMENT '本期已还利息',
  paid_total decimal(18,2) NOT NULL DEFAULT '0.00' COMMENT '本期已还总额',
  status enum('Pending','Paid','Overdue') NOT NULL DEFAULT 'Pending' COMMENT '还款状态',
  paid_at DATETIME NULL COMMENT '还款时间',
  penalty_amount DECIMAL(18,2) DEFAULT 0.00 COMMENT '逾期罚息金额',
  remark VARCHAR(500) DEFAULT '' COMMENT '逾期/扣款备注',
  created_at timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  update_time datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (plan_id),
  KEY idx_loan_plan (loan_id),
  KEY idx_due_date (due_date),
  CONSTRAINT repayment_plans_ibfk_1 FOREIGN KEY (loan_id) REFERENCES loans (loan_id) ON DELETE CASCADE,
  CONSTRAINT repayment_plans_chk_1 CHECK ((principal >= 0)),
  CONSTRAINT repayment_plans_chk_2 CHECK ((interest >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ==========================
-- recommendations (clerk -> customer -> project)
-- ==========================
CREATE TABLE recommendations (
  recommendation_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  clerk_id BIGINT UNSIGNED NOT NULL,
  customer_id BIGINT UNSIGNED NOT NULL,
  project_id BIGINT UNSIGNED NOT NULL,
  recommend_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (clerk_id) REFERENCES clerks(clerk_id) ON DELETE RESTRICT,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
  FOREIGN KEY (project_id) REFERENCES loan_projects(project_id) ON DELETE RESTRICT,
  INDEX idx_recommend (clerk_id, project_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- auditors
-- ==========================
CREATE TABLE auditors (
  auditor_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNIQUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_auditor_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  INDEX idx_auditor_user_id ON customers(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- approval_records (approvals for applications)
-- ==========================
CREATE TABLE approval_records (
  approval_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT UNSIGNED NOT NULL,
  auditor_id BIGINT UNSIGNED NOT NULL,
  approval_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approval_result ENUM('Approved','Rejected') NOT NULL,
  approved_amount DECIMAL(18,2),
  approved_term_months SMALLINT UNSIGNED,
  approved_rate DECIMAL(5,4),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (application_id) REFERENCES loan_applications(application_id) ON DELETE CASCADE,
  FOREIGN KEY (auditor_id) REFERENCES auditors(auditor_id) ON DELETE RESTRICT,
  INDEX idx_app_approval (application_id, approval_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- credit_reports
-- ==========================
CREATE TABLE credit_reports (
  report_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id BIGINT UNSIGNED NOT NULL,
  total_debt DECIMAL(18,2) NOT NULL DEFAULT 0.00,
  report_date DATE NOT NULL DEFAULT (CURRENT_DATE),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
  INDEX idx_credit_customer (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- loan_history (past loans stored under a credit report)
-- ==========================
CREATE TABLE loan_history (
  history_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  report_id BIGINT UNSIGNED NOT NULL,
  loan_date DATE,
  loan_amount DECIMAL(18,2),
  settled_date DATE,
  overdue_count SMALLINT UNSIGNED DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (report_id) REFERENCES credit_reports(report_id) ON DELETE CASCADE,
  INDEX idx_report_history (report_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- credit_cards (under a credit_report)
-- ==========================
CREATE TABLE credit_cards (
  card_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  report_id BIGINT UNSIGNED NOT NULL,
  repay_account_id BIGINT UNSIGNED NOT NULL,
  customer_id BIGINT UNSIGNED DEFAULT NULL,
  bank_name VARCHAR(150),
  card_tail CHAR(4),
  currency VARCHAR(10),
  credit_limit DECIMAL(18,2) DEFAULT 0.00,
  used_limit DECIMAL(18,2) DEFAULT 0.00,
  is_overdue BOOLEAN DEFAULT FALSE,
  update_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
  bill_day TINYINT NOT NULL DEFAULT 5,
  due_day TINYINT NOT NULL DEFAULT 25,
  last_bill_date DATE DEFAULT NULL,
  current_bill_amount DECIMAL(18,2) DEFAULT 0.00,
  overdue_days INT DEFAULT 0,
  penalty_rate DECIMAL(5,4) NOT NULL DEFAULT 0.0005 COMMENT '罚息日利率（默认0.05%）',
  is_compound TINYINT NOT NULL DEFAULT 1 COMMENT '是否按月复利（1=是，0=否）',
  total_penalty DECIMAL(18,2) DEFAULT 0.00 COMMENT '累计罚息金额',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (report_id) REFERENCES credit_reports(report_id) ON DELETE CASCADE,
  FOREIGN KEY (repay_account_id) REFERENCES accounts(customer_id) ON DELETE CASCADE,
  FOREIGN KEY (customer_id) REFERENCES customers(account_id) ON DELETE CASCADE,
  INDEX idx_report_cards (report_id),
  INDEX idx_card_repay_account (repay_account_id),
  INDEX idx_card_customer (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- admins
-- ==========================
CREATE TABLE admins (   -- only one admin
  admin_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNIQUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_admin_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  INDEX idx_admin_user_id ON customers(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- discount_policies
-- ==========================
CREATE TABLE discount_policies (
  policy_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  project_id BIGINT UNSIGNED NOT NULL,
--  target_group VARCHAR(200), -- free text like 'teachers' or JSON in future
  discount_rate DECIMAL(5,4) NOT NULL DEFAULT 0.0, -- e.g., 0.05 = 5%
  start_date DATE,
  end_date DATE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (project_id) REFERENCES loan_projects(project_id) ON DELETE CASCADE,
  INDEX idx_policy_project (project_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- discount_conditions
-- ==========================
CREATE TABLE discount_conditions (
  condition_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  policy_id BIGINT UNSIGNED NOT NULL,
  field_name VARCHAR(80) NOT NULL, -- e.g., occupation, annual_income
  operator VARCHAR(10) NOT NULL,   -- e.g., =, >=, <=
  condition_value VARCHAR(200) NOT NULL, -- e.g., 'Teacher' or '100000'
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (policy_id) REFERENCES discount_policies(policy_id) ON DELETE CASCADE,
  INDEX idx_policy_cond (policy_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ==========================
-- users: 登录认证表（所有用户）
-- ==========================
CREATE TABLE users (
  user_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(64) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  salt VARCHAR(64) NOT NULL,
  role ENUM('customer', 'clerk', 'auditor', 'admin') NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  status ENUM('active', 'disabled') DEFAULT 'active'    -- 注销/正常
);

-- ==========================
-- follow_records (逾期贷款跟进日志表)
-- 作用：记录营业员对逾期贷款客户的跟进内容、结果、时间等信息
-- ==========================
CREATE TABLE follow_records (
  follow_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '跟进日志ID（主键）',
  loan_id BIGINT UNSIGNED NOT NULL COMMENT '关联的贷款ID',
  customer_id BIGINT UNSIGNED NOT NULL COMMENT '关联的客户ID（冗余存储，方便查询）',
  clerk_id BIGINT UNSIGNED NOT NULL COMMENT '跟进的营业员ID',
  follow_content TEXT NOT NULL COMMENT '跟进内容（如：已联系客户，承诺3日内还款）',
  follow_result ENUM('未接通','承诺还款','拒绝还款','其他') NOT NULL DEFAULT '其他' COMMENT '跟进结果',
  follow_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '跟进时间',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间（审计用）',

  FOREIGN KEY (loan_id) REFERENCES loans(loan_id) ON DELETE CASCADE,  -- 贷款删除则跟进记录也删除
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,  -- 客户删除则跟进记录也删除
  FOREIGN KEY (clerk_id) REFERENCES clerks(clerk_id) ON DELETE RESTRICT,  -- 营业员删除不影响跟进记录（审计需要）

  INDEX idx_loan_follow (loan_id, follow_time),
  INDEX idx_customer_follow (customer_id, follow_time),
  INDEX idx_clerk_follow (clerk_id, follow_time),
  INDEX idx_follow_result (follow_result)  -- 按跟进结果筛选
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='逾期贷款跟进日志表';

-- ==========================
-- Useful summary indexes (optional)
-- ==========================
CREATE INDEX idx_customer_search_all
  ON customers (gender, birth_date, occupation(50), title(50), annual_income, employment_years, marital_status);



---- 系统报警日志表（适配自动扣款失败报警）
--CREATE TABLE system_alerts (
--  alert_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '报警ID（主键）',
--  alert_type VARCHAR(30) NOT NULL COMMENT '报警类型：deduction_fail(扣款失败)、overdue(逾期)',
--  related_loan_id BIGINT UNSIGNED NOT NULL COMMENT '关联贷款ID',
--  alert_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '报警触发时间',
--  handler_id BIGINT UNSIGNED NULL COMMENT '处理人ID（营业员ID）',
--  handle_status ENUM('pending', 'processing', 'resolved') DEFAULT 'pending' COMMENT '处理状态',
--  handle_time DATETIME NULL COMMENT '处理完成时间',
--  PRIMARY KEY (alert_id),
--  INDEX idx_alert_loan (related_loan_id),
--  INDEX idx_alert_type_status (alert_type, handle_status),
--  FOREIGN KEY (related_loan_id) REFERENCES loans(loan_id) ON DELETE CASCADE,
--  FOREIGN KEY (handler_id) REFERENCES clerks(clerk_id) ON DELETE SET NULL
--) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系统报警日志表（自动扣款/逾期）';

-- ==========================================================
-- End of schema
-- ==========================================================
