import hashlib
import os
from datetime import datetime
from decimal import Decimal

from flask import request, jsonify, send_file

from .customer import customer_bp
from ..common.decorators import customer_required
from ..utils.db import DB
from ..utils.customer_task import *
from ..utils.cache import acquire_lock, release_lock, get_cache, set_cache, incr_counter, delete_cache


@customer_bp.route("/apply", methods=["POST"])
@customer_required
def apply_loan(_current_user=None, _current_customer=None, **kwargs):
    """
    申请贷款（预览还款计划）
    请求 JSON:
    {
      "project_id": 1,          # 必填：贷款项目ID
      "applied_amount": 100000, # 必填：申请金额
      "applied_term_months": 12 # 必填：申请期限
    }
    返回: preview_rate + 还款计划 + 项目信息（供前端确认后提交）
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        # 校验
        is_valid, error_msg, validated_params = validate_loan_application_params(data)
        if not is_valid:
            return jsonify({"error": error_msg}), 400

        proj = validated_params["project"]
        applied_amount = validated_params["applied_amount"]
        applied_term = validated_params["applied_term"]
        preview_rate = validated_params["preview_rate"]
        discount_rate = validated_params["discount_rate"]
        project_repayment_method = proj["repayment_method"]
        project_id = validated_params["project_id"]

        preview_rate = float(preview_rate)
        discount_rate = float(discount_rate)
        applied_amount_float = float(applied_amount)

        # 1. 缓存贷款项目信息，有效期1小时
        project_cache_key = f"loan_project:{project_id}"
        cached_project = get_cache(project_cache_key)
        if not cached_project:
            # 转换项目信息中的 Decimal 类型为 float 或 str
            cached_proj = {
                "project_id": proj["project_id"],
                "project_name": proj["project_name"],
                "repayment_method": proj["repayment_method"],
                "min_amount": float(proj["min_amount"]),
                "max_amount": float(proj["max_amount"]),
                "min_annual_rate": float(proj["min_annual_rate"]),
                "max_annual_rate": float(proj["max_annual_rate"]),
                "overdue_rate": float(proj["overdue_rate"])
            }
            # 存入缓存
            set_cache(project_cache_key, cached_proj, expire=3600)

        # 2. 生成还款计划缓存键
        plan_cache_str = f"{applied_amount_float}:{applied_term}:{preview_rate}:{project_repayment_method}"
        plan_cache_key = f"repayment_plan:{hashlib.md5(plan_cache_str.encode()).hexdigest()}"

        # 尝试从缓存获取还款计划，有效期1小时
        cached_plan = get_cache(plan_cache_key)
        if cached_plan:
            plan = cached_plan
        else:
            # 还款计划生成
            plan = generate_repayment_schedule(
                principal=applied_amount_float,
                annual_rate=preview_rate,
                months=applied_term,
                repayment_method=project_repayment_method
            )
            for item in plan:
                for key, value in item.items():
                    if isinstance(value, Decimal):
                        item[key] = float(value)
            # 存入缓存
            set_cache(plan_cache_key, plan, expire=3600)

        project_info = {
            "project_id": proj["project_id"],
            "project_name": proj["project_name"],
            "repayment_method": project_repayment_method,
            "min_amount": float(proj["min_amount"]),
            "max_amount": float(proj["max_amount"]),
            "min_annual_rate": float(proj["min_annual_rate"]),
            "max_annual_rate": float(proj["max_annual_rate"]),
            "overdue_rate": float(proj["overdue_rate"])
        }

        # 返回预览结果（透传。前端需保存这些 params，提交时传给 /submit）
        return jsonify({
            "code": 200,
            "message": "预览还款计划成功",
            "preview_data": {  # 前端需保存该对象，提交时透传
                "project_id": validated_params["project_id"],
                "applied_amount": applied_amount_float,
                "applied_term_months": applied_term
            },
            "project_info": project_info,
            "preview_rate": preview_rate,
            "discount_rate": discount_rate,
            "repayment_plan": plan
        }), 200

    except Exception as e:
        print(f"申请贷款（预览）失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@customer_bp.route("/loan-applications/submit", methods=["POST"])
@customer_required
def submit_application(_current_user=None, _current_customer=None, **kwargs):
    """
    提交贷款申请（写入loan_applications表）
    请求 JSON: 前端透传 apply 接口返回的 preview_data + 可选的 clerk_id + 可选的 selected_policy_id
    {
      "preview_data": {             # 必须：从 apply 接口返回的 preview_data 透传
        "project_id": 1,
        "applied_amount": 100000,
        "applied_term_months": 12
      },
      "clerk_id": 123,              # 可选：营业员ID
      "selected_policy_id": 456     # 用户选择的优惠政策ID（可选）
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        # 1. 读取请求参数
        preview_data = data.get("preview_data")
        clerk_id = data.get("clerk_id")
        selected_policy_id = data.get("selected_policy_id")
        customer_id = _current_customer["customer_id"]

        if not preview_data:
            return jsonify({"error": "请先预览还款计划"}), 400

        # 2. 限流：1小时内最多提交3次贷款申请
        apply_count = incr_counter(f"loan_apply_count:{customer_id}", expire=3600)
        if apply_count > 3:
            return jsonify({"error": "贷款申请次数过多，请1小时后再试"}), 429

        # 3. 生成唯一锁键，防止同一客户重复提交相同的贷款申请
        lock_key = f"loan_apply_lock:{customer_id}:{preview_data['project_id']}:{preview_data['applied_amount']}:{preview_data['applied_term_months']}"

        # 获取分布式锁，有效期10秒
        lock_id = acquire_lock(lock_key, expire=10)
        if not lock_id:
            return jsonify({"error": "申请提交中，请稍后再试"}), 400

        try:
            # 4. 公共参数校验
            is_valid, error_msg, validated_params = validate_loan_application_params(preview_data)
            if not is_valid:
                return jsonify({"error": f"参数校验失败：{error_msg}"}), 400

            project_id = validated_params["project_id"]
            applied_amount = validated_params["applied_amount"]
            applied_term = validated_params["applied_term"]
            preview_rate = validated_params["preview_rate"]

            # 5. 校验用户选择的优惠政策（仅当传入 selected_policy_id 时校验）
            if selected_policy_id:
                # 5.1 校验优惠政策是否存在且未过期
                policy_check_sql = """
                    SELECT 1 
                    FROM discount_policies 
                    WHERE policy_id = %s 
                      AND project_id = %s  # 确保优惠属于当前申请的贷款项目
                      AND (start_date IS NULL OR start_date <= CURDATE()) 
                      AND (end_date IS NULL OR end_date >= CURDATE())
                """
                policy_exist = DB.fetch_one(policy_check_sql, (selected_policy_id, project_id))
                if not policy_exist:
                    return jsonify({
                        "error": "选择的优惠政策不存在、已过期，或不属于当前贷款项目"
                    }), 400

                # 提前校验用户是否符合优惠基础条件（避免无效选择）
                from ..utils.check_disc import check_discount_eligibility
                is_eligible, _ = check_discount_eligibility(_current_customer["customer_id"], selected_policy_id)
                if not is_eligible:
                    return jsonify({"error": "您暂不符合该优惠政策的申请条件"}), 400

            # 6. 插入 loan_applications 表
            insert_sql = """
                INSERT INTO loan_applications (
                    customer_id, project_id, applied_amount, applied_term_months, 
                    preview_rate, clerk_id, selected_policy_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cust_id = _current_customer["customer_id"]
            app_id = DB.execute(
                insert_sql,
                (
                    cust_id,
                    project_id,
                    applied_amount,
                    applied_term,
                    preview_rate,
                    clerk_id,
                    selected_policy_id
                )
            )

            # 7. 清除客户贷款申请列表缓存，确保数据一致性
            delete_cache(f"customer_loan_applications:{customer_id}")
            delete_cache(f"customer_loan_application_detail:{customer_id}:{app_id}")

            # 8. 返回提交结果
            return jsonify({
                "code": 201,
                "message": "贷款申请提交成功",
                "application_id": app_id,
                "application_info": {
                    "customer_id": cust_id,
                    "project_id": project_id,
                    "applied_amount": float(applied_amount),
                    "applied_term_months": applied_term,
                    "preview_rate": preview_rate,
                    "status": "Pending",
                    "clerk_id": clerk_id,
                    "selected_policy_id": selected_policy_id
                }
            }), 201
        finally:
            # 释放锁
            release_lock(lock_key, lock_id)

    except Exception as e:
        print(f"提交贷款申请失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# ==========================
# 取消贷款申请（仅待审核状态）
# ==========================
@customer_bp.route("/loan-applications/<int:application_id>/cancel", methods=["POST"])
@customer_required
def cancel_application(_current_customer=None, application_id=None, **kwargs):
    """
    客户取消贷款申请
    校验条件：1. 申请是自己的 2. 申请状态为Pending（待审核）
    """
    try:
        customer_id = _current_customer["customer_id"]

        # 1. 校验申请归属和状态
        application = DB.fetch_one("""
            SELECT status FROM loan_applications
            WHERE application_id = %s AND customer_id = %s
        """, (application_id, customer_id))
        if not application:
            return jsonify({"error": "贷款申请不存在或无权限"}), 404
        if application['status'] != 'Pending':
            return jsonify({"error": f"申请当前状态为【{application['status']}】，无法取消"}), 400

        # 2. 更新申请状态为Cancelled
        DB.execute("""
            UPDATE loan_applications
            SET status = 'Cancelled'
            WHERE application_id = %s
        """, (application_id,))

        # 清除客户贷款申请列表缓存
        delete_cache(f"customer_loan_applications:{customer_id}")
        delete_cache(f"customer_loan_application_detail:{customer_id}:{application_id}")

        return jsonify({
            "message": "贷款申请取消成功",
            "application_id": application_id,
            "cancel_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }), 200

    except Exception as e:
        print(f"取消申请失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# ==========================
# 查看我的贷款申请列表
# ==========================
@customer_bp.route("/loan-applications", methods=["GET"])
@customer_required
def get_my_loan_applications(_current_customer, **kwargs):
    """客户查询自己的贷款申请列表"""
    customer_id = _current_customer["customer_id"]
    try:
        # 1. 生成缓存键
        cache_key = f"customer_loan_applications:{customer_id}"

        # 2. 尝试从缓存获取贷款申请列表，有效期5分钟
        cached_applications = get_cache(cache_key)
        if cached_applications:
            return cached_applications

        # 3. 缓存未命中，从数据库查询
        # 子查询获取每个申请的最新审核记录ID，关联后仅取最新一条
        applications = DB.fetch_all("""
            SELECT 
                la.application_id, la.project_id, lp.project_name,
                la.applied_amount, la.applied_term_months, la.preview_rate,
                la.status, la.application_date,
                ar.approval_result, ar.approved_amount, ar.approved_term_months,
                ar.approved_rate, ar.approval_time,
                lc.contract_status
            FROM loan_applications la
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            -- 子查询：获取每个申请的最新审核记录ID
            LEFT JOIN (
                SELECT application_id, MAX(approval_id) AS latest_approval_id
                FROM approval_records
                GROUP BY application_id
            ) latest_ar ON la.application_id = latest_ar.application_id
            -- 关联最新审核记录
            LEFT JOIN approval_records ar ON latest_ar.latest_approval_id = ar.approval_id
            LEFT JOIN loan_contracts lc ON la.application_id = lc.application_id
            WHERE la.customer_id = %s
            ORDER BY la.application_date DESC
        """, (customer_id,))

        formatted = []
        # 额外防护：通过application_id去重
        app_id_set = set()
        for app in applications:
            app_id = app['application_id']
            if app_id in app_id_set:
                continue  # 跳过重复的申请ID
            app_id_set.add(app_id)

            base = {
                "application_id": app_id,
                "project_name": app['project_name'],
                "applied_amount": float(app['applied_amount']) if app['applied_amount'] else 0.0,
                "applied_term_months": app['applied_term_months'],
                "application_date": app['application_date'].strftime("%Y-%m-%d %H:%M"),
                "status": app['status'],
                "contract_status": app['contract_status'] or "None",
                "action": []
            }
            # 动态生成可执行操作（当前 status 能够做的）
            if app['status'] == 'Pending':
                base["action"].append("cancel")
            elif app['status'] == 'Approved':
                base["action"].extend(["download_contract", "sign_contract"])

            # 补充最新审核详情
            if app['approval_result']:
                base["approval_details"] = {
                    "approval_result": app['approval_result'],
                    "approved_amount": float(app['approved_amount']) if app['approved_amount'] else 0.0,
                    "approved_term_months": app['approved_term_months'],
                    "approved_rate": float(app['approved_rate'] * 100) if app['approved_rate'] else 0.0,
                    "approval_time": app['approval_time'].strftime("%Y-%m-%d %H:%M") if app['approval_time'] else None
                }
            formatted.append(base)

        result = {"total_count": len(formatted), "loan_applications": formatted}

        # 4. 存入缓存，有效期5分钟
        set_cache(cache_key, result, expire=300)

        return result
    except Exception as e:
        raise Exception(f"查询申请列表失败：{str(e)}")


@customer_bp.route("/loan-applications/<int:application_id>", methods=["GET"])
@customer_required
def get_application_detail(_current_customer, application_id, **kwargs):
    """客户查询单个申请详情"""
    customer_id = _current_customer["customer_id"]
    try:
        # 生成缓存键
        cache_key = f"customer_loan_application_detail:{customer_id}:{application_id}"
        # 尝试从缓存获取，有效期5分钟
        cached_detail = get_cache(cache_key)
        if cached_detail:
            return cached_detail
        application = DB.fetch_one("""
            SELECT 
                la.*, lp.project_name, lp.repayment_method, lp.overdue_rate,
                ar.approval_result, ar.approved_amount, ar.approved_term_months,
                ar.approved_rate, ar.approval_time,
                lc.contract_status
            FROM loan_applications la
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            LEFT JOIN approval_records ar ON la.application_id = ar.application_id
            LEFT JOIN loan_contracts lc ON la.application_id = lc.application_id
            WHERE la.application_id = %s AND la.customer_id = %s
        """, (application_id, customer_id))
        if not application:
            raise ValueError("贷款申请不存在或无权限查看")

        detail = {
            "application_id": application['application_id'],
            "project_info": {
                "project_name": application['project_name'],
                "repayment_method": application['repayment_method'],
                "overdue_rate_float": float(application['overdue_rate']) if application['overdue_rate'] else 0.3,
                "overdue_rate_desc": f"逾期按原年利率上浮{float(application['overdue_rate']) * 100 if application['overdue_rate'] else 30}%"
            },
            "applied_info": {
                "applied_amount": float(application['applied_amount']),
                "applied_term_months": application['applied_term_months'],
                "preview_rate": float(application['preview_rate'] * 100) if application['preview_rate'] else 0.0,
                "application_date": application['application_date'].strftime("%Y-%m-%d %H:%M")
            },
            "status": application['status'],
            "contract_status": application['contract_status'] or "None",
            "approval_details": None
        }
        if application['approval_result']:
            detail["approval_details"] = {
                "approval_result": application['approval_result'],
                "approved_amount": float(application['approved_amount']) if application['approved_amount'] else 0.0,
                "approved_term_months": application['approved_term_months'],
                "approved_rate": float(application['approved_rate'] * 100) if application['approved_rate'] else 0.0,
                "approval_time": application['approval_time'].strftime("%Y-%m-%d %H:%M") if application[
                    'approval_time'] else None
            }
        # 存入缓存，有效期5分钟
        set_cache(cache_key, detail, expire=300)
        return detail
    except Exception as e:
        raise Exception(f"查询申请详情失败：{str(e)}")


@customer_bp.route("/loan-applications/<int:application_id>/contract/download", methods=["GET"])
@customer_required
def download_contract(_current_customer=None, application_id=None, **kwargs):
    """
    客户下载自己的贷款合同
    校验条件：1. 申请是自己的 2. 申请状态为Approved 3. 合同存在
    """
    try:
        customer_id = _current_customer["customer_id"]

        # 1. 校验申请归属和状态
        application = DB.fetch_one("""
            SELECT status FROM loan_applications
            WHERE application_id = %s AND customer_id = %s
        """, (application_id, customer_id))
        if not application:
            return jsonify({"error": "贷款申请不存在或无权限"}), 404
        if application['status'] != 'Approved':
            return jsonify({"error": "仅审核通过的申请可下载合同"}), 400

        # 2. 查询合同路径
        contract = DB.fetch_one("""
            SELECT contract_path FROM loan_contracts
            WHERE application_id = %s
        """, (application_id,))
        if not contract or not os.path.exists(contract['contract_path']):
            return jsonify({"error": "合同文件不存在，请联系客服"}), 404

        # 3. 返回文件下载（as_attachment=True 强制下载）
        return send_file(
            contract['contract_path'],
            as_attachment=True,
            download_name=f"贷款合同_{application_id}_{datetime.now().strftime('%Y%m%d')}.pdf",
            mimetype="application/pdf"
        )

    except Exception as e:
        print(f"下载合同失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500
