from flask import Blueprint, request, jsonify, send_file
from datetime import datetime
from decimal import Decimal

from ..common.decorators import customer_required
from ..utils.customer_task import *
from ..utils.cache import get_cache, set_cache, delete_cache  # 导入 Redis 缓存工具

customer_bp = Blueprint("customer", __name__)

from . import credit_card, accounts, loan_applications, profile


@customer_bp.route("/transactions", methods=["GET"])
@customer_required
def list_transactions(_current_user=None, _current_customer=None, **kwargs):
    """
    查看银行流水
    可选参数：
      account_id, tx_type(Deposit,Withdrawal,...), date_from, date_to
    """
    try:
        account_id = request.args.get("account_id")
        tx_type = request.args.get("tx_type")
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")

        cust_id = _current_customer["customer_id"]

        # 生成缓存键，包含所有查询参数
        cache_key = f"dlms:customer_transactions:{cust_id}"
        if account_id:
            cache_key += f":account_{account_id}"
        if tx_type:
            cache_key += f":type_{tx_type}"
        if date_from:
            cache_key += f":from_{date_from}"
        if date_to:
            cache_key += f":to_{date_to}"

        # 尝试从缓存获取，有效期5分钟
        cached_txs = get_cache(cache_key)
        if cached_txs:
            return jsonify({"transactions": cached_txs}), 200

        sql = """SELECT t.* FROM transactions t
                 JOIN accounts a ON t.account_id = a.account_id
                 WHERE a.customer_id = %s"""
        params = [cust_id]
        if account_id:
            sql += " AND a.account_id = %s"
            params.append(account_id)
        if tx_type:
            sql += " AND t.tx_type = %s"
            params.append(tx_type)
        if date_from:
            sql += " AND t.tx_date >= %s"
            params.append(date_from)
        if date_to:
            sql += " AND t.tx_date <= %s"
            params.append(date_to)

        sql += " ORDER BY t.tx_date DESC"

        txs = DB.fetch_all(sql, tuple(params))

        # 存入缓存，有效期5分钟
        set_cache(cache_key, txs, expire=300)

        return jsonify({"transactions": txs}), 200
    except Exception as e:
        print(f"查询流水失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


@customer_bp.route("/projects", methods=["GET"])
@customer_required
def list_loan_projects(_current_user=None, _current_customer=None, **kwargs):
    """
    列出贷款项目，展示所有可用的优惠策略（折扣利率+条件），不做条件校验
    可选参数: active=true/false/all
    返回字段包含 recommended（是否被营业员推荐）
    """

    def format_datetime(dt):
        if isinstance(dt, (datetime, date)):
            return dt.strftime("%Y-%m-%d %H:%M:%S") if isinstance(dt, datetime) else dt.strftime("%Y-%m-%d")
        return dt

    try:
        active_param = request.args.get("active", "true").strip().lower()
        if active_param not in ["true", "false", "all"]:
            active_param = "true"

        # 验证当前客户信息
        if not _current_customer or "customer_id" not in _current_customer:
            print("错误：_current_customer 缺失或格式错误")
            return jsonify({"error": "用户身份验证失败"}), 401
        cust_id = _current_customer["customer_id"]
        cache_key = f"dlms:loan_projects:{cust_id}:{active_param}"

        # 清除缓存
        delete_cache(cache_key) 

        cached_projs = get_cache(cache_key)
        if cached_projs:
            print(f"命中缓存，直接返回数据，缓存键: {cache_key}")
            return jsonify(cached_projs), 200

        # 1. 查询贷款项目主数据
        base_sql = """SELECT * FROM loan_projects"""
        if active_param == "true":
            base_sql += " WHERE active = 1"
        elif active_param == "false":
            base_sql += " WHERE active = 0"
        base_sql += " ORDER BY created_at DESC"

        projs = DB.fetch_all(base_sql, None)
        if not projs:
            result = {"projects": [], "total": 0, "message": "暂无贷款项目",
                      "valid_terms": "申请期限仅支持 3/6/12/24/36/48/60 个月"}
            set_cache(cache_key, result, expire=3600)
            return jsonify(result), 200

        # 2. 查询推荐记录（修复SQL语法+详细日志）
        project_ids = [p["project_id"] for p in projs]
        recommended_project_ids = set()
        rec_sql = ""
        params = ()

        if project_ids:
            placeholders = ",".join(["%s"] * len(project_ids))
            rec_sql = f"""
                SELECT DISTINCT project_id 
                FROM recommendations 
                WHERE customer_id = %s
                  AND project_id IN ({placeholders})
            """
            params = (cust_id,) + tuple(project_ids)
            recs = DB.fetch_all(rec_sql, params) or []
            # 确保 recs 是列表且每个元素有 project_id 字段
            recommended_project_ids = {
                r["project_id"] for r in recs
                if isinstance(r, dict) and "project_id" in r
            }
        else:
            recs = []

        # 3. 组装返回结果
        result_projects = []
        for proj in projs:
            pid = proj["project_id"]
            # 打印每个项目的推荐状态
            is_recommended = pid in recommended_project_ids
            print(f"项目ID {pid}: 推荐状态 = {is_recommended}")

            # 查询优惠政策
            policy_sql = """
                SELECT dp.policy_id, dp.discount_rate, dp.start_date, dp.end_date
                FROM discount_policies dp
                WHERE dp.project_id = %s
                  AND (dp.start_date IS NULL OR dp.start_date <= CURDATE())
                  AND (dp.end_date IS NULL OR dp.end_date >= CURDATE())
                ORDER BY dp.discount_rate DESC
            """
            policies = DB.fetch_all(policy_sql, (pid,)) or []

            discount_info_list = []
            for policy in policies:
                cond_sql = """
                    SELECT field_name, operator, condition_value 
                    FROM discount_conditions 
                    WHERE policy_id = %s
                """
                conditions = DB.fetch_all(cond_sql, (policy["policy_id"],)) or []

                try:
                    min_rate = Decimal(str(proj["min_annual_rate"]))
                    discount_rate = Decimal(str(policy["discount_rate"]))
                    reference_rate = float(min_rate * (1 - discount_rate))
                except (ValueError, TypeError):
                    reference_rate = 0.0

                discount_info = {
                    "policy_id": policy["policy_id"],
                    "discount_rate": float(policy["discount_rate"]),
                    "discount_desc": f"利率减免{float(policy['discount_rate']) * 100:.1f}%",
                    "start_date": format_datetime(policy["start_date"]),
                    "end_date": format_datetime(policy["end_date"]),
                    "conditions": conditions,
                    "reference_rate": reference_rate
                }
                discount_info_list.append(discount_info)

            # 计算逾期日利率
            try:
                min_annual_rate = Decimal(str(proj["min_annual_rate"]))
                overdue_rate = Decimal(str(proj["overdue_rate"]))
                overdue_daily_rate = (min_annual_rate / 365) * (1 + overdue_rate)
                overdue_daily_rate = float(overdue_daily_rate)
            except (ValueError, TypeError):
                overdue_daily_rate = 0.0

            project_info = {
                "project_id": pid,
                "project_name": proj["project_name"],
                "repayment_method": proj["repayment_method"],
                "min_amount": float(proj["min_amount"]),
                "max_amount": float(proj["max_amount"]),
                "min_term_months": int(proj["min_term_months"]),
                "max_term_months": int(proj["max_term_months"]),
                "min_annual_rate": float(proj["min_annual_rate"]),
                "max_annual_rate": float(proj["max_annual_rate"]),
                "overdue_rate": float(proj["overdue_rate"]),
                "active": bool(proj["active"]),
                "created_at": format_datetime(proj["created_at"]),
                "allow_early_repayment": bool(proj["allow_early_repayment"]),
                "recommended": is_recommended,  # 最终推荐状态
                "overdue_daily_rate": overdue_daily_rate,
                "discount_policies": discount_info_list
            }
            result_projects.append(project_info)

        response = {
            "projects": result_projects,
            "total": len(result_projects),
            "valid_terms": "申请期限仅支持 3/6/12/24/36/48/60 个月",
            "message": "查询成功"
        }

        set_cache(cache_key, response, expire=3600)
        return jsonify(response), 200

    except Exception as e:
        import traceback
        print(f"查询贷款项目失败: {str(e)}\n{traceback.format_exc()}")
        return jsonify({"error": "服务器错误，查询贷款项目失败"}), 500


@customer_bp.route("/projects/<int:project_id>/discounts", methods=["GET"])
@customer_required
def get_project_discounts(project_id, _current_user=None, _current_customer=None, **kwargs):
    """
    客户查看指定贷款项目的可用优惠策略（含自身是否符合条件）
    核心修正：展示所有有效优惠（即使用户不符合），仅标记不符合状态+原因
    :param project_id: 贷款项目ID
    :return: 优惠策略列表（含条件、客户匹配状态）
    """
    try:
        cust_id = _current_customer["customer_id"]

        # 生成缓存键
        cache_key = f"dlms:project_discounts:{project_id}:{cust_id}"

        # 尝试从缓存获取，有效期30分钟
        cached_discounts = get_cache(cache_key)
        if cached_discounts:
            return jsonify(cached_discounts), 200

        # 1. 查询指定项目的所有有效优惠策略
        discount_sql = """
            SELECT 
                dp.policy_id,
                dp.discount_rate,
                dp.start_date,
                dp.end_date
            FROM discount_policies dp
            WHERE dp.project_id = %s
              AND (dp.start_date IS NULL OR dp.start_date <= CURDATE())
              AND (dp.end_date IS NULL OR dp.end_date >= CURDATE())
            ORDER BY dp.discount_rate DESC
        """
        discount_list = DB.fetch_all(discount_sql, (project_id,))
        if not discount_list:
            response = {
                "code": 200,
                "message": "该贷款项目暂无可用优惠策略",
                "discounts": []
            }
            # 存入缓存，有效期30分钟
            set_cache(cache_key, response, expire=1800)
            return jsonify(response), 200

        # 2. 逐个处理优惠策略：查询条件 + 校验客户是否符合
        result_discounts = []
        for discount in discount_list:
            policy_id = discount["policy_id"]
            discount_rate = float(discount["discount_rate"])

            # 2.1 查询该优惠的所有条件
            condition_sql = """
                SELECT 
                    condition_id,
                    field_name,
                    operator,
                    condition_value
                FROM discount_conditions
                WHERE policy_id = %s
            """
            conditions = DB.fetch_all(condition_sql, (policy_id,))

            # 2.2 校验当前客户是否符合该优惠条件
            from ..utils.check_disc import check_discount_eligibility
            is_eligible, check_msg = check_discount_eligibility(cust_id, policy_id)

            # 2.3 构造条件展示文本（便于前端理解，如"职业 = 教师"）
            condition_texts = []
            for cond in conditions:
                condition_texts.append(f"{cond['field_name']} {cond['operator']} {cond['condition_value']}")

            # 2.4 组装优惠信息（保留所有优惠，仅标记状态）
            result_discounts.append({
                "policy_id": policy_id,
                "discount_rate": discount_rate,  # 折扣率（如0.05=5%）
                "discount_desc": f"{discount_rate * 100:.2f}%利率折扣",
                "start_date": discount["start_date"].strftime("%Y-%m-%d") if discount["start_date"] else None,
                "end_date": discount["end_date"].strftime("%Y-%m-%d") if discount["end_date"] else None,
                # 优惠条件（必返，即使无条件）
                "conditions": conditions,
                "condition_texts": condition_texts if conditions else ["无优惠条件"],  # 无条件时标注
                # 客户匹配状态（核心：无论是否符合都返回）
                "is_eligible": is_eligible,  # true=符合，false=不符合
                "check_msg": check_msg if not is_eligible else "您符合该优惠条件"
            })

        # 3. 返回最终结果（包含所有有效优惠）
        response = {
            "code": 200,
            "message": "查询优惠策略成功",
            "project_id": project_id,
            "discounts": result_discounts
        }

        # 存入缓存，有效期30分钟
        set_cache(cache_key, response, expire=1800)

        return jsonify(response), 200

    except Exception as e:
        print(f"查询项目优惠策略失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.get("/loans/contracts/<int:contract_id>/prepare")
@customer_required
def prepare_contract_sign(contract_id, _current_customer, **kwargs):
    """合同签署前置：展示合同信息+用户可用账户列表"""
    try:
        # 生成缓存键
        cache_key = f"dlms:contract_prepare:{contract_id}:{_current_customer['customer_id']}"

        # 尝试从缓存获取，有效期10分钟
        cached_data = get_cache(cache_key)
        if cached_data:
            return jsonify(cached_data), 200

        # 1. 核心校验：合同归属+状态
        contract = DB.fetch_one("""
            SELECT lc.contract_id, lc.application_id, lc.contract_status,
                   la.status as app_status,
                   ar.approved_amount, ar.approved_term_months, ar.approved_rate
            FROM loan_contracts lc
            LEFT JOIN loan_applications la ON lc.application_id = la.application_id
            LEFT JOIN approval_records ar ON la.application_id = ar.application_id
            WHERE lc.contract_id = %s AND la.customer_id = %s
            ORDER BY ar.approval_time DESC LIMIT 1
        """, (contract_id, _current_customer["customer_id"]))

        if not contract:
            return jsonify({"code": 403, "message": "无权操作该合同"}), 403

        if contract["contract_status"] == "Signed":
            return jsonify({"code": 400, "message": "合同已签署，无需重复操作"}), 400

        if contract["contract_status"] == "Cancelled" or contract["app_status"] != "Approved":
            return jsonify({"code": 400, "message": "合同状态异常，仅审核通过的待签署合同可操作"}), 400

        # 2. 查询用户名下所有账户（含状态+征信备注，供后续关联征信）
        user_accounts = DB.fetch_all("""
            SELECT 
                account_id, 
                card_number, 
                bank_name, 
                account_name, 
                deposit_balance,
                account_type,
                account_status,  -- 账户状态
                status_update_time
            FROM accounts 
            WHERE customer_id = %s
            ORDER BY 
                account_status = 'Normal' DESC,  -- 正常账户优先展示
                created_at DESC  -- 同状态下最新创建的优先
        """, (_current_customer["customer_id"],))

        if not user_accounts:
            return jsonify({"code": 400, "message": "您暂无可用账户，请先开立账户后签署合同"}), 400

        # 3. 格式化账户数据（含状态+征信信息，脱敏处理）
        formatted_accounts = []
        status_mapping = {  # 状态易读化（前端展示）
            "Normal": "正常",
            "Frozen": "冻结",
            "Closed": "销户",
            "Restricted": "受限"
        }

        for acc in user_accounts:
            # 卡号脱敏
            card = acc["card_number"]
            masked_card = f"{card[:6]}******{card[-4:]}" if len(card) >= 10 else card

            is_available = acc["account_status"] == "Normal"  # 仅正常账户可选择
            status_cn = status_mapping.get(acc["account_status"], "未知")
            status_update_time = acc["status_update_time"].strftime("%Y-%m-%d %H:%M:%S") if acc[
                "status_update_time"] else None

            formatted_accounts.append({
                "account_id": acc["account_id"],
                "display_name": f"{acc['bank_name']}（{masked_card}）",
                "account_name": acc["account_name"],
                "deposit_balance": float(acc["deposit_balance"]),
                "account_type": "I类账户" if acc["account_type"] == "I" else "II类账户",
                # 新增：状态相关（供前端展示+征信追溯）
                "account_status": acc["account_status"],
                "account_status_cn": status_cn,
                "is_available": is_available,  # 是否可选择（仅正常账户可勾选）
                "status_update_time": status_update_time
            })

        # 4. 构造返回结果（区分可用/不可用账户，便于前端展示）
        available_accounts = [acc for acc in formatted_accounts if acc["is_available"]]
        unavailable_accounts = [acc for acc in formatted_accounts if not acc["is_available"]]

        if not available_accounts:
            response = {
                "code": 400,
                "message": "您暂无正常状态的账户，请先解冻/激活账户后再签署合同",
                "data": {"unavailable_accounts": unavailable_accounts}
            }
            return jsonify(response), 400

        response = {
            "code": 200,
            "data": {
                "contract_info": {
                    "contract_id": contract["contract_id"],
                    "approved_amount": float(contract["approved_amount"]),
                    "approved_term_months": contract["approved_term_months"],
                    "approved_rate": float(contract["approved_rate"])
                },
                "available_accounts": available_accounts,  # 可选择的正常账户
                "unavailable_accounts": unavailable_accounts,  # 不可用账户（供用户查看原因）
                "tips": "仅正常状态的账户可选择为收款 / 还款账户"
            }
        }

        # 存入缓存，有效期10分钟
        set_cache(cache_key, response, expire=600)

        return jsonify(response), 200

    except Exception as e:
        print(f"加载合同签署页面失败（征信关联）：{str(e)}")
        return jsonify({"code": 500, "message": "系统异常，请稍后重试"}), 500


@customer_bp.get("/loans/contracts/available")
@customer_required
def get_available_contracts(_current_customer, **kwargs):
    """
    客户查询可签署的合同（状态为Generated，且申请已Approved）
    返回：合同ID、关联的申请ID、合同生成时间等信息
    """
    try:
        # 生成缓存键
        cache_key = f"dlms:available_contracts:{_current_customer['customer_id']}"

        # 尝试从缓存获取，有效期5分钟
        cached_contracts = get_cache(cache_key)
        if cached_contracts:
            return jsonify(cached_contracts), 200

        # 查询当前客户可签署的合同
        contracts = DB.fetch_all("""
            SELECT lc.contract_id, lc.application_id, lc.contract_path, lc.created_at,
                   la.applied_amount, la.applied_term_months, la.preview_rate,
                   lp.project_name
            FROM loan_contracts lc
            LEFT JOIN loan_applications la ON lc.application_id = la.application_id
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            WHERE la.customer_id = %s
              AND la.status = 'Approved'
              AND lc.contract_status = 'Generated'
            ORDER BY lc.created_at DESC
        """, (_current_customer["customer_id"],))

        # 格式化返回数据
        formatted_contracts = []
        for contract in contracts:
            formatted_contracts.append({
                "contract_id": contract["contract_id"],
                "application_id": contract["application_id"],
                "project_name": contract["project_name"],
                "applied_amount": float(contract["applied_amount"]),
                "applied_term_months": contract["applied_term_months"],
                "preview_rate": float(contract["preview_rate"]) if contract["preview_rate"] else 0.0,
                "contract_create_time": contract["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
                "contract_download_url": f"/customer/loans/contracts/{contract['contract_id']}/download"  # 可选：合同下载链接
            })

        response = {
            "code": 200,
            "message": "查询可签署合同成功",
            "data": {
                "total": len(formatted_contracts),
                "contracts": formatted_contracts
            }
        }

        # 存入缓存，有效期5分钟
        set_cache(cache_key, response, expire=300)

        return jsonify(response), 200

    except Exception as e:
        return jsonify({
            "code": 500,
            "message": f"查询可签署合同失败：{str(e)}"
        }), 500


@customer_bp.post("/loans/contracts/<int:contract_id>/sign")
@customer_required
def confirm_contract_sign(contract_id, _current_customer, **kwargs):
    """确认签署合同：接收收款/还款账户，完成签署+放款 JSON {"receive_account_id": xxx, "auto_repay_account_id": xxx}"""
    # 初始化事务状态，防止未执行START TRANSACTION时触发ROLLBACK
    transaction_started = False
    try:
        # 1. 接收参数（用户填写的收款/还款账户）
        data = request.get_json()
        required_params = ["receive_account_id", "auto_repay_account_id"]
        missing_params = [p for p in required_params if p not in data or not data[p]]
        if missing_params:
            return jsonify({
                "code": 400,
                "message": f"缺少必填参数：{', '.join(missing_params)}"
            }), 400

        receive_account_id = data["receive_account_id"]  # 收款账户ID
        auto_repay_account_id = data["auto_repay_account_id"]  # 还款账户ID

        # 2. 校验合同状态（提前拦截已签署/作废的合同）
        contract = DB.fetch_one("""
            SELECT lc.contract_id, lc.application_id, lc.contract_status,
                   la.customer_id, ar.approved_amount, ar.approved_term_months, ar.approved_rate,
                   lp.project_name, lp.repayment_method, lp.overdue_rate, lp.allow_early_repayment
            FROM loan_contracts lc
            LEFT JOIN loan_applications la ON lc.application_id = la.application_id
            LEFT JOIN approval_records ar ON la.application_id = ar.application_id
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            WHERE lc.contract_id = %s AND la.customer_id = %s
            ORDER BY ar.approval_time DESC LIMIT 1
        """, (contract_id, _current_customer["customer_id"]))

        if not contract:
            return jsonify({
                "code": 403,
                "message": "无权签署该合同"
            }), 403

        if contract["contract_status"] in ["Signed", "Cancelled"]:
            return jsonify({
                "code": 400,
                "message": f"合同状态为{contract['contract_status']}，无法签署"
            }), 400

        # 3. 校验收款/还款账户（归属+状态）
        def validate_account(account_id, customer_id):
            """校验账户合法性"""
            account = DB.fetch_one("""
                SELECT account_id, deposit_balance, account_status
                FROM accounts 
                WHERE account_id = %s AND customer_id = %s
            """, (account_id, customer_id))
            if not account:
                raise ValueError(f"账户ID {account_id} 不存在或不属于您")
            if account["account_status"] != "Normal":
                raise ValueError(f"账户ID {account_id} 状态异常（冻结/销户），无法使用")
            return account

        # 校验收款账户
        receive_account = validate_account(receive_account_id, _current_customer["customer_id"])
        # 校验还款账户
        repay_account = validate_account(auto_repay_account_id, _current_customer["customer_id"])

        # 4. 开启事务（标记事务已启动）
        DB.execute("START TRANSACTION")
        transaction_started = True
        sign_time = datetime.now()
        loan_amount = Decimal(str(contract["approved_amount"]))

        # 5. 先执行所有操作，最后修改合同状态
        # 5.1 放款：打款到收款账户（增加账户余额）
        new_receive_balance = (Decimal(str(receive_account["deposit_balance"])) + loan_amount).quantize(Decimal('0.00'))
        current_loan_balance = Decimal(str(receive_account.get("loan_balance", 0)))  # 获取当前贷款余额
        new_loan_balance = (current_loan_balance + loan_amount).quantize(Decimal('0.00'))
        DB.execute("""
            UPDATE accounts 
            SET deposit_balance = %s, loan_balance = %s
            WHERE account_id = %s
        """, (new_receive_balance, new_loan_balance, receive_account_id))

        # 5.2 生成贷款记录（移除receive/repay账户字段，仅保留核心字段）
        DB.execute("""
            INSERT INTO loans (
                application_id, customer_id, loan_date, loan_amount,
                annual_rate, total_terms, monthly_due_day, overdue_rate,
                allow_early_repayment, total_due, remaining_principal
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            contract["application_id"],
            _current_customer["customer_id"],
            sign_time,
            loan_amount,
            Decimal(str(contract["approved_rate"])),
            contract["approved_term_months"],
            sign_time.day,  # 还款日=签署日的日
            Decimal(str(contract["overdue_rate"] or 0)),
            contract["allow_early_repayment"],
            Decimal('0.00'),  # 总应还金额后续计算
            loan_amount  # 初始剩余本金=放款金额
        ))
        # 获取刚生成的loan_id
        loan_id = DB.fetch_one("""
            SELECT loan_id FROM loans WHERE application_id = %s ORDER BY loan_id DESC LIMIT 1
        """, (contract["application_id"]))["loan_id"]

        # 调用add_loan_history函数，写入贷款发放记录
        from .loan_history import add_loan_history, refresh_customer_debt
        history_result = add_loan_history(loan_id)
        if history_result["code"] != 200:
            # 贷款历史记录添加失败，抛出异常触发事务回滚
            raise ValueError(f"添加贷款历史记录失败：{history_result['message']}")

        # 刷新客户负债总额
        refresh_customer_debt(_current_customer["customer_id"])

        # 5.3 记录放款流水（传入正确的loan_id，解决外键约束）
        DB.execute("""
            INSERT INTO transactions (
                account_id, tx_date, tx_type, amount, account_balance,
                related_loan_id, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            receive_account_id,
            sign_time,
            "LoanDisbursement",  # 匹配transactions表的tx_type枚举
            loan_amount,  # 正数表示入账
            new_receive_balance,
            loan_id,  # 传入正确的loan_id，而非application_id
            sign_time
        ))

        # 5.4 生成还款计划
        repayment_schedule = generate_repayment_schedule(
            principal=float(contract["approved_amount"]),
            annual_rate=float(contract["approved_rate"]),
            months=contract["approved_term_months"],
            repayment_method=contract["repayment_method"],
            start_date=sign_time.date()
        )
        # 写入还款计划表
        total_due = 0
        for plan in repayment_schedule:
            total_due += plan["payment"]
            DB.execute("""
                INSERT INTO repayment_plans (
                    loan_id, term, due_date, principal, interest, total_due,
                    paid_principal, paid_interest, paid_total, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Pending')
            """, (
                loan_id,
                plan["period"],
                date.fromisoformat(plan["due_date"]),
                Decimal(str(plan["principal_due"])),
                Decimal(str(plan["interest_due"])),
                Decimal(str(plan["payment"])),
                Decimal('0.00'),
                Decimal('0.00'),
                Decimal('0.00')
            ))

        # 5.5 更新贷款总应还金额
        DB.execute("""
            UPDATE loans SET total_due = %s WHERE loan_id = %s
        """, (Decimal(str(round(total_due, 2))), loan_id))

        # 5.6 最后修改合同状态+绑定账户：所有操作成功后执行
        DB.execute("""
            UPDATE loan_contracts 
            SET receive_account_id = %s,
                auto_repay_account_id = %s,
                contract_status = 'Signed',
                sign_time = %s
            WHERE contract_id = %s
        """, (receive_account_id, auto_repay_account_id, sign_time, contract_id))

        # 6. 所有操作成功，提交事务
        DB.execute("COMMIT")
        transaction_started = False  # 事务已提交，重置标记

        # 7. 清除相关缓存，确保数据一致性
        customer_id = _current_customer["customer_id"]
        delete_cache(f"dlms:available_contracts:{customer_id}")
        delete_cache(f"dlms:contract_prepare:{contract_id}:{customer_id}")
        delete_cache(f"dlms:customer_loan_applications:{customer_id}")

        # 8. 返回签署成功结果
        return jsonify({
            "code": 200,
            "message": "合同签署成功，贷款已发放至您的收款账户！",
            "data": {
                "contract_id": contract_id,
                "loan_id": loan_id,
                "sign_time": sign_time.strftime("%Y-%m-%d %H:%M:%S"),
                "receive_account": {
                    "account_id": receive_account_id,
                    "balance_after_issuance": float(new_receive_balance)
                },
                "auto_repay_account": {
                    "account_id": auto_repay_account_id
                },
                "loan_info": {
                    "loan_amount": float(loan_amount),
                    "annual_rate": float(contract["approved_rate"]),
                    "total_terms": contract["approved_term_months"],
                    "monthly_due_day": sign_time.day
                },
                # 贷款历史记录确认信息
                "loan_history": {
                    "message": "贷款历史记录已创建",
                    "customer_id": _current_customer["customer_id"]
                }
            }
        }), 200

    except ValueError as e:
        # 参数/账户校验失败，回滚事务
        if transaction_started:
            DB.execute("ROLLBACK")
        return jsonify({
            "code": 400,
            "message": str(e)
        }), 400
    except Exception as e:
        # 所有未知错误，强制回滚事务
        if transaction_started:
            DB.execute("ROLLBACK")
        # 兜底：强制将合同状态改回原状态（防止回滚失败）
        DB.execute("""
            UPDATE loan_contracts 
            SET contract_status = 'Draft' 
            WHERE contract_id = %s AND contract_status = 'Signed'
        """, (contract_id,))
        return jsonify({
            "code": 500,
            "message": f"签署合同失败：{str(e)}"
        }), 500


@customer_bp.route("/loans", methods=["GET"])
@customer_required
def list_loans(_current_user=None, _current_customer=None, **kwargs):
    """查看贷款申请（application） / 贷款（loan）"""
    try:
        cust_id = _current_customer["customer_id"]
        query_type = request.args.get("type", "loan").lower()

        # 生成缓存键
        cache_key = f"dlms:customer_loans:{cust_id}:{query_type}"

        # 尝试从缓存获取，有效期5分钟
        cached_result = get_cache(cache_key)
        if cached_result:
            return jsonify(cached_result), 200

        result = {}

        # 查已放款贷款
        if query_type in ["loan", "all"]:
            sql = """
                SELECT * FROM loans 
                WHERE customer_id = %s 
                ORDER BY loan_date DESC
            """
            loans = DB.fetch_all(sql, (cust_id,))

            # 转换loans中的datetime和Decimal类型
            formatted_loans = []
            for loan in loans:
                formatted_loan = {}
                for k, v in loan.items():
                    if isinstance(v, Decimal):
                        formatted_loan[k] = float(v)
                    elif isinstance(v, datetime):
                        formatted_loan[k] = v.strftime("%Y-%m-%d %H:%M:%S")
                    else:
                        formatted_loan[k] = v
                formatted_loans.append(formatted_loan)
            result["loans"] = formatted_loans

        # 查贷款申请
        if query_type in ["application", "all"]:
            sql = """
                SELECT * FROM loan_applications
                WHERE customer_id = %s 
                ORDER BY application_date DESC
            """
            apps = DB.fetch_all(sql, (cust_id,))

            # 转换loan_applications中的datetime和Decimal类型
            formatted_apps = []
            for app in apps:
                formatted_app = {}
                for k, v in app.items():
                    if isinstance(v, Decimal):
                        formatted_app[k] = float(v)
                    elif isinstance(v, datetime):
                        formatted_app[k] = v.strftime("%Y-%m-%d %H:%M:%S")
                    else:
                        formatted_app[k] = v
                formatted_apps.append(formatted_app)
            result["loan_applications"] = formatted_apps

        # 存入缓存，有效期5分钟
        set_cache(cache_key, result, expire=300)

        return jsonify(result), 200

    except Exception as e:
        print(f"查询贷款失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.route("/loans/<int:loan_id>", methods=["GET"])
@customer_required
def loan_detail(loan_id, _current_user=None, _current_customer=None, **kwargs):
    """查看单笔贷款详情和还款计划"""
    try:
        cust_id = _current_customer["customer_id"]

        # 生成缓存键
        cache_key = f"dlms:loan_detail:{loan_id}:{cust_id}"

        # 尝试从缓存获取，有效期5分钟
        cached_detail = get_cache(cache_key)
        if cached_detail:
            return jsonify(cached_detail), 200

        # 查询贷款详情
        loan_sql = """
            SELECT l.loan_id, l.application_id, l.customer_id, l.loan_date, l.loan_amount, 
                   l.annual_rate, l.total_terms, l.monthly_due_day, l.overdue_rate, 
                   l.allow_early_repayment, l.total_due, l.total_paid, l.paid_terms, 
                   l.is_settled, l.remaining_principal, l.created_at, l.update_time, l.settled_at,
                   la.project_id, lp.project_name, lp.repayment_method
            FROM loans l
            LEFT JOIN loan_applications la ON l.application_id = la.application_id
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            WHERE l.loan_id = %s AND l.customer_id = %s
        """
        loan = DB.fetch_one(loan_sql, (loan_id, cust_id))
        if not loan:
            return jsonify({"error": "贷款不存在"}), 404

        # 查询还款计划
        plans_sql = """
            SELECT * FROM repayment_plans 
            WHERE loan_id = %s 
            ORDER BY term ASC
        """
        plans = DB.fetch_all(plans_sql, (loan_id,))

        # 转换 loan 中的 datetime/date 和 Decimal 类型
        formatted_loan = {}
        for k, v in loan.items():
            if isinstance(v, Decimal):
                formatted_loan[k] = float(v)
            elif isinstance(v, (datetime, date)):
                formatted_loan[k] = v.strftime("%Y-%m-%d %H:%M:%S")
            else:
                formatted_loan[k] = v

        # 转换 plans 中的 datetime/date 和 Decimal 类型
        formatted_plans = []
        for plan in plans:
            formatted_plan = {}
            for k, v in plan.items():
                if isinstance(v, Decimal):
                    formatted_plan[k] = float(v)
                elif isinstance(v, (datetime, date)):
                    formatted_plan[k] = v.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    formatted_plan[k] = v
            formatted_plans.append(formatted_plan)

        # 计算贷款状态
        loan_status = "正常"
        if formatted_loan["is_settled"]:
            loan_status = "已结清"
        else:
            # 检查是否有逾期未还的还款计划
            today = datetime.now().date()
            for plan in plans:  # 使用原始 plans 数据，而不是 formatted_plans
                # 直接获取 due_date，避免类型转换问题
                due_date = plan["due_date"]
                # 确保 due_date 是 date 类型
                if isinstance(due_date, datetime):
                    due_date = due_date.date()
                if due_date < today and plan["status"] != "Paid":
                    loan_status = "逾期"
                    break

        # 构建返回结果
        result = {
            "code": 200,
            "message": "查询贷款详情成功",
            "data": {
                "loan": formatted_loan,
                "loan_status": loan_status,  # 新增：贷款状态（正常/逾期/已结清）
                "repayment_plans": formatted_plans,
                "repayment_summary": {  # 新增：还款摘要
                    "total_terms": formatted_loan["total_terms"],
                    "paid_terms": formatted_loan["paid_terms"],
                    "remaining_terms": formatted_loan["total_terms"] - formatted_loan["paid_terms"],
                    "total_due": formatted_loan["total_due"],
                    "total_paid": formatted_loan["total_paid"],
                    "remaining_amount": formatted_loan["total_due"] - formatted_loan["total_paid"],
                    "remaining_principal": formatted_loan["remaining_principal"]
                }
            }
        }

        # 存入缓存，有效期5分钟
        set_cache(cache_key, result, expire=300)

        return jsonify(result), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            "code": 500,
            "message": f"查询贷款详情失败：{str(e)}"
        }), 500


@customer_bp.route("/loans/<int:loan_id>/repayment-amount", methods=["GET"])
@customer_required
def get_repayment_amount(_current_customer=None, loan_id=None, **kwargs):
    """
    查询指定贷款的当前应还总金额（含逾期罚息）
    返回：当期应还、逾期本金/利息、累计逾期罚息、总应还金额
    """
    try:
        customer_id = _current_customer["customer_id"]

        # 生成缓存键
        cache_key = f"dlms:repayment_amount:{loan_id}:{customer_id}"

        # 尝试从缓存获取，有效期1分钟（因为还款金额可能频繁变化）
        cached_amount = get_cache(cache_key)
        if cached_amount:
            return jsonify(cached_amount), 200

        # 1. 校验贷款归属（防止查询他人贷款）
        loan = DB.fetch_one("""
            SELECT l.loan_id, l.overdue_rate 
            FROM loans l 
            WHERE l.loan_id = %s AND l.customer_id = %s
        """, (loan_id, customer_id))
        if not loan:
            return jsonify({"error": "贷款记录不存在或不属于当前用户"}), 404

        # 2. 计算待还金额（分正常待还+逾期待还）
        # 2.1 正常待还（未到期/已到期未逾期）
        normal_amount_sql = """
            SELECT SUM(total_due) as normal_total 
            FROM repayment_plans 
            WHERE loan_id = %s AND status = 'Pending'
        """
        normal_amount = DB.fetch_one(normal_amount_sql, (loan_id,))["normal_total"] or Decimal("0")

        # 2.2 逾期待还（已逾期未结清）+ 计算逾期罚息
        overdue_detail_sql = """
            SELECT 
                rp.plan_id, rp.term, rp.due_date, rp.total_due,
                DATEDIFF(CURDATE(), rp.due_date) as overdue_days,
                rp.principal, rp.interest
            FROM repayment_plans rp
            WHERE rp.loan_id = %s AND rp.status = 'Overdue'
        """
        overdue_details = DB.fetch_all(overdue_detail_sql, (loan_id,))

        total_overdue_principal = Decimal("0")  # 逾期本金总和
        total_overdue_interest = Decimal("0")  # 逾期正常利息总和
        total_overdue_penalty = Decimal("0")  # 逾期罚息总和
        overdue_list = []

        overdue_rate = Decimal(str(loan["overdue_rate"]))  # 逾期年利率
        for item in overdue_details:
            overdue_days = item["overdue_days"]
            if overdue_days <= 0:
                continue  # 无逾期

            # 逾期罚息 = 当期应还总额 × 逾期日利率 × 逾期天数
            daily_overdue_rate = overdue_rate / Decimal("365")
            penalty = item["total_due"] * daily_overdue_rate * Decimal(str(overdue_days))

            # 累加统计
            total_overdue_principal += item["principal"]
            total_overdue_interest += item["interest"]
            total_overdue_penalty += penalty

            overdue_list.append({
                "term": item["term"],
                "due_date": item["due_date"].strftime("%Y-%m-%d"),
                "overdue_days": overdue_days,
                "original_due": float(item["total_due"]),
                "penalty": float(penalty),
                "total_due_with_penalty": float(item["total_due"] + penalty)
            })

        # 总应还金额 = 正常待还 + 逾期应还（本金+利息） + 逾期罚息
        total_due_amount = normal_amount + total_overdue_principal + total_overdue_interest + total_overdue_penalty

        result = {
            "loan_id": loan_id,
            "normal_due_amount": float(normal_amount),  # 正常待还（未逾期）
            "overdue_summary": {
                "total_overdue_principal": float(total_overdue_principal),
                "total_overdue_interest": float(total_overdue_interest),
                "total_overdue_penalty": float(total_overdue_penalty),
                "total_overdue_due": float(total_overdue_principal + total_overdue_interest + total_overdue_penalty)
            },
            "total_due_amount": float(total_due_amount),  # 总应还金额
            "overdue_details": overdue_list  # 各期逾期明细
        }

        # 存入缓存，有效期1分钟
        set_cache(cache_key, result, expire=60)

        return jsonify(result), 200

    except Exception as e:
        print(f"查询应还金额失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.post("/loans/repay")
@customer_required
def active_repay(_user_id, _current_customer, **kwargs):
    """
    主动/提前还款接口
    请求JSON：
    {
      "loan_id": 1,                // 贷款ID
      "repay_type": "full/partial",// 还款类型：全额/部分
      "repay_amount": 5000,        // 部分还款时必填，全额时可不传
      "account_id": 123            // 用户选择的还款账户
    }
    """
    try:
        # 1. 接收并校验请求参数
        data = request.get_json()
        required_params = ["loan_id", "repay_type", "account_id"]
        missing_params = [p for p in required_params if p not in data or not data[p]]
        if missing_params:
            return jsonify({
                "code": 400,
                "message": f"缺少必填参数：{', '.join(missing_params)}"
            }), 400

        # 参数类型转换+合法性校验
        try:
            loan_id = int(data["loan_id"])
            repay_type = data["repay_type"].lower()  # 统一小写避免大小写问题
            repay_amount = data.get("repay_amount")
            account_id = int(data["account_id"])

            # 还款类型校验
            if repay_type not in ["full", "partial"]:
                raise ValueError("repay_type 仅支持 full/partial")
            # 部分还款金额校验
            if repay_type == "partial":
                if not repay_amount:
                    raise ValueError("部分还款时必须传入repay_amount")
                repay_amount = Decimal(str(repay_amount)).quantize(Decimal('0.00'))
                if repay_amount <= 0:
                    raise ValueError("部分还款金额必须大于0")
            else:
                repay_amount = None  # 全额还款无需金额
        except (ValueError, InvalidOperation) as e:
            return jsonify({
                "code": 400,
                "message": f"参数格式错误：{str(e)}（loan_id/account_id为整数，repay_amount为正数）"
            }), 400

        # 2. 校验贷款权限和状态
        loan = DB.fetch_one("""
            SELECT l.loan_id, l.remaining_principal, l.is_settled, l.loan_amount
            FROM loans l
            WHERE l.loan_id = %s AND l.customer_id = %s
        """, (loan_id, _current_customer["customer_id"]))
        if not loan:
            return jsonify({
                "code": 403,
                "message": "无权操作该贷款（贷款不存在或不属于当前用户）"
            }), 403

        # 校验贷款是否已结清
        loan_remaining = Decimal(str(loan["remaining_principal"])).quantize(Decimal('0.00'))
        if loan["is_settled"] or loan_remaining <= 0:
            return jsonify({
                "code": 400,
                "message": "该贷款已结清，无需还款"
            }), 400

        # 3. 校验还款账户
        account = DB.fetch_one("""
            SELECT account_id, deposit_balance
            FROM accounts 
            WHERE account_id = %s AND customer_id = %s
        """, (account_id, _current_customer["customer_id"]))
        if not account:
            return jsonify({
                "code": 403,
                "message": "所选还款账户不存在或不属于当前用户"
            }), 403

        # 账户余额转换为Decimal
        account_balance = Decimal(str(account["deposit_balance"])).quantize(Decimal('0.00'))

        # 4. 初始化剩余本金（兜底逻辑：若剩余本金为0，重置为放款金额）
        if loan_remaining == 0:
            DB.execute("""
                UPDATE loans SET remaining_principal = loan_amount WHERE loan_id = %s
            """, (loan_id,))
            # 重新获取剩余本金
            loan_remaining = DB.fetch_one("""
                SELECT loan_amount FROM loans WHERE loan_id = %s
            """, (loan_id,))["loan_amount"]
            loan_remaining = Decimal(str(loan_remaining)).quantize(Decimal('0.00'))

        # 5. 计算还款金额
        try:
            repay_calc = calculate_repayment_amount(loan_id, repay_type, repay_amount)
        except ValueError as e:
            return jsonify({
                "code": 400,
                "message": f"还款金额计算失败：{str(e)}"
            }), 400

        # 6. 校验账户余额是否足够
        if account_balance < repay_calc["total_repay"]:
            return jsonify({
                "code": 400,
                "message": f"还款账户余额不足！当前余额：{float(account_balance)}元，需还款：{float(repay_calc['total_repay'])}元"
            }), 400

        # 7. 开启事务（保证所有操作原子性）
        DB.execute("START TRANSACTION")
        tx_time = datetime.now()

        # 8. 扣减账户余额
        new_account_balance = (account_balance - repay_calc["total_repay"]).quantize(Decimal('0.00'))
        DB.execute("""
            UPDATE accounts 
            SET deposit_balance = %s
            WHERE account_id = %s
        """, (new_account_balance, account_id))

        # 9. 记录交易流水
        DB.execute("""
            INSERT INTO transactions (
                account_id, tx_date, tx_type, amount, account_balance,
                related_loan_id, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            account_id,
            tx_time,
            "LoanPayment",  # 交易类型：贷款还款
            -repay_calc["total_repay"],  # 负数表示支出
            new_account_balance,
            loan_id,
            tx_time
        ))

        # 10. 更新贷款表
        is_settled = 1 if repay_calc["remaining_principal"] <= 0 else 0
        DB.execute("""
            UPDATE loans 
            SET remaining_principal = %s,
                paid_terms = paid_terms + %s,
                total_paid = total_paid + %s,
                is_settled = %s
            WHERE loan_id = %s
        """, (
            repay_calc["remaining_principal"],
            1 if repay_type == "full" else 0,  # 全额还款已还期数+1
            repay_calc["total_repay"],
            is_settled,
            loan_id
        ))

        # 11. 更新还款计划表
        if repay_type == "full":
            # 全额还款：标记所有未还计划为已结清
            DB.execute("""
                UPDATE repayment_plans 
                SET paid_principal = principal,
                    paid_interest = interest,
                    paid_total = total_due,
                    status = 'Paid',
                    update_time = %s  
                WHERE loan_id = %s AND status = 'Pending'
            """, (tx_time, loan_id,))
        else:
            # 部分还款：支持提前还多期（依次覆盖未还期数，直到金额用完）
            remaining_repay_amount = repay_calc["total_repay"]  # 剩余待分配的还款金额
            paid_terms_count = 0  # 记录本次还清的期数

            # 1. 查询所有未还计划（按期数升序）
            pending_plans = DB.fetch_all("""
                SELECT plan_id, principal, interest, total_due, paid_principal, paid_interest, paid_total
                FROM repayment_plans 
                WHERE loan_id = %s AND status = 'Pending' 
                ORDER BY term ASC
            """, (loan_id,))

            if not pending_plans:
                raise ValueError("无未还款的还款计划，无法完成部分还款")

            # 2. 依次处理每一期计划，直到金额用完或所有期数还清
            for plan in pending_plans:
                if remaining_repay_amount <= 0:
                    break  # 金额用完，停止处理后续期数

                plan_id = plan["plan_id"]
                # 当期剩余未还金额 = 当期总应还 - 当期已还
                plan_remaining = (Decimal(str(plan["total_due"])) - Decimal(str(plan["paid_total"]))).quantize(
                    Decimal('0.00'))

                if plan_remaining <= 0:
                    continue  # 该期已还清（理论上不会出现，因筛选了Pending状态）

                # 3. 计算当期可分配的还款金额（不超过当期剩余未还金额）
                allocate_amount = min(remaining_repay_amount, plan_remaining)

                # 4. 拆分本金和利息（按当期本金、利息占比分配）
                total_principal_interest = Decimal(str(plan["principal"])) + Decimal(str(plan["interest"]))
                if total_principal_interest <= 0:
                    allocate_principal = allocate_amount
                    allocate_interest = Decimal("0.00")
                else:
                    principal_ratio = Decimal(str(plan["principal"])) / total_principal_interest
                    interest_ratio = Decimal(str(plan["interest"])) / total_principal_interest
                    allocate_principal = (allocate_amount * principal_ratio).quantize(Decimal('0.00'))
                    allocate_interest = (allocate_amount * interest_ratio).quantize(Decimal('0.00'))

                # 5. 更新当期已还金额
                new_paid_principal = (Decimal(str(plan["paid_principal"])) + allocate_principal).quantize(
                    Decimal('0.00'))
                new_paid_interest = (Decimal(str(plan["paid_interest"])) + allocate_interest).quantize(Decimal('0.00'))
                new_paid_total = (Decimal(str(plan["paid_total"])) + allocate_amount).quantize(Decimal('0.00'))

                # 6. 判断当期是否还清（修复：检查paid_total是否等于total_due）
                plan_total_due = Decimal(str(plan["total_due"]))
                is_plan_paid = new_paid_total >= plan_total_due
                new_status = "Paid" if is_plan_paid else "Pending"

                # 7. 执行更新
                DB.execute("""
                    UPDATE repayment_plans 
                    SET paid_principal = %s,
                        paid_interest = %s,
                        paid_total = %s,
                        status = %s,
                        update_time = %s
                    WHERE plan_id = %s
                """, (
                    new_paid_principal,
                    new_paid_interest,
                    new_paid_total,
                    new_status,
                    tx_time,
                    plan_id
                ))

                # 8. 更新剩余还款金额和已还清期数
                remaining_repay_amount = (remaining_repay_amount - allocate_amount).quantize(Decimal('0.00'))
                if is_plan_paid:
                    paid_terms_count += 1

            # 9. 更新贷款表的已还期数（累计本次还清的期数）
            DB.execute("""
                UPDATE loans 
                SET paid_terms = paid_terms + %s
                WHERE loan_id = %s
            """, (paid_terms_count, loan_id,))

            # 更新剩余期数计算
            # 重新查询未还计划数，作为最终的剩余期数
            remaining_terms = DB.fetch_one("""
                SELECT COUNT(*) as count
                FROM repayment_plans
                WHERE loan_id = %s AND status = 'Pending'
            """, (loan_id,))["count"]
            # 更新 repay_calc 中的剩余期数
            repay_calc["remaining_terms"] = remaining_terms

        # 12. 提交事务
        DB.execute("COMMIT")

        # 13. 清除相关缓存，确保数据一致性
        customer_id = _current_customer["customer_id"]
        delete_cache(f"dlms:repayment_amount:{loan_id}:{customer_id}")
        delete_cache(f"dlms:loan_detail:{loan_id}:{customer_id}")
        delete_cache(f"dlms:customer_loans:{customer_id}:loan")
        delete_cache(f"dlms:customer_loans:{customer_id}:all")
        delete_cache(f"dlms:repayment_plans:{loan_id}:{customer_id}")

        # 14. 返回成功响应
        return jsonify({
            "code": 200,
            "message": "还款成功！",
            "data": {
                "loan_id": loan_id,
                "repay_type": repay_type,
                "repay_amount": float(repay_calc["total_repay"]),
                "principal_part": float(repay_calc["principal_part"]),  # 本次还款本金部分
                "interest_part": float(repay_calc["interest_part"]),  # 本次还款利息部分
                "remaining_principal": float(repay_calc["remaining_principal"]),  # 剩余本金
                "remaining_terms": repay_calc["remaining_terms"],  # 剩余期数
                "tx_time": tx_time.strftime("%Y-%m-%d %H:%M:%S"),  # 交易时间
                "used_account_id": account_id,  # 还款账户ID
                "account_balance_after": float(new_account_balance)  # 还款后账户余额
            }
        }), 200

    except Exception as e:
        # 异常回滚事务，避免数据不一致
        DB.execute("ROLLBACK")
        print(f"主动还款接口异常：{str(e)}")  # 日志排查
        return jsonify({
            "code": 500,
            "message": f"还款失败：{str(e)}"
        }), 500


@customer_bp.get("/loans/<int:loan_id>/repayment_plans")
@customer_required
def get_repayment_plans(loan_id, _current_customer, **kwargs):
    """查询指定贷款的还款计划"""
    try:
        # 1. 校验贷款归属（确保用户只能查自己的贷款）
        loan = DB.fetch_one("""
            SELECT loan_id FROM loans 
            WHERE loan_id = %s AND customer_id = %s
        """, (loan_id, _current_customer["customer_id"]))
        if not loan:
            return jsonify({
                "code": 403,
                "message": "无权查询该贷款的还款计划（贷款不存在或不属于当前用户）"
            }), 403

        # 生成缓存键
        cache_key = f"dlms:repayment_plans:{loan_id}:{_current_customer['customer_id']}"

        # 尝试从缓存获取，有效期5分钟
        cached_plans = get_cache(cache_key)
        if cached_plans:
            return jsonify(cached_plans), 200

        # 2. 查询还款计划
        plans = DB.fetch_all("""
            SELECT 
                plan_id, 
                term, 
                due_date, 
                principal, 
                interest, 
                total_due, 
                paid_principal, 
                paid_interest, 
                paid_total, 
                status,
                created_at,
                update_time
            FROM repayment_plans 
            WHERE loan_id = %s
            ORDER BY term ASC  -- 按期数升序排列
        """, (loan_id,))

        # 3. 格式化返回数据
        formatted_plans = []
        for plan in plans:
            # 计算当期未还金额
            unpaid_principal = round(float(plan["principal"]) - float(plan["paid_principal"]), 2)
            unpaid_interest = round(float(plan["interest"]) - float(plan["paid_interest"]), 2)
            unpaid_total = round(float(plan["total_due"]) - float(plan["paid_total"]), 2)

            formatted_plans.append({
                "plan_id": plan["plan_id"],
                "term": plan["term"],  # 期数（第1期/第2期...）
                "due_date": plan["due_date"].strftime("%Y-%m-%d") if plan["due_date"] else None,  # 还款日格式化
                "principal_due": round(float(plan["principal"]), 2),  # 本期应还本金
                "interest_due": round(float(plan["interest"]), 2),  # 本期应还利息
                "total_due": round(float(plan["total_due"]), 2),  # 本期应还总额
                "paid_principal": round(float(plan["paid_principal"]), 2),  # 本期已还本金
                "paid_interest": round(float(plan["paid_interest"]), 2),  # 本期已还利息
                "paid_total": round(float(plan["paid_total"]), 2),  # 本期已还总额
                "unpaid_principal": unpaid_principal,  # 本期未还本金
                "unpaid_interest": unpaid_interest,  # 本期未还利息
                "unpaid_total": unpaid_total,  # 本期未还总额
                "status": plan["status"],  # 还款状态（Pending/Paid/Overdue）
                "created_at": plan["created_at"].strftime("%Y-%m-%d %H:%M:%S") if plan["created_at"] else None,
                "update_time": plan["update_time"].strftime("%Y-%m-%d %H:%M:%S") if plan["update_time"] else None
            })

        # 4. 返回结果
        response = {
            "code": 200,
            "message": "查询还款计划成功",
            "data": {
                "loan_id": loan_id,
                "repayment_plans": formatted_plans,
                "total_terms": len(formatted_plans)  # 总期数
            }
        }

        # 存入缓存，有效期5分钟
        set_cache(cache_key, response, expire=300)

        return jsonify(response), 200

    except Exception as e:
        print(f"查询还款计划失败：{str(e)}")
        return jsonify({
            "code": 500,
            "message": f"查询还款计划失败：{str(e)}"
        }), 500
