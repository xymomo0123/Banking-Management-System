from decimal import Decimal, getcontext, InvalidOperation
from ..utils.db import DB


def check_discount_eligibility(customer_id, policy_id):
    """
    校验客户是否符合指定优惠政策的条件
    :param customer_id: 客户ID
    :param policy_id: 优惠政策ID
    :return: (是否符合, 结果值) 结果值：符合时返回折扣率，不符合时返回错误信息
    """
    try:
        # 1. 查询优惠政策基础信息（校验是否存在且未过期）
        policy_sql = """
            SELECT discount_rate, project_id 
            FROM discount_policies 
            WHERE policy_id = %s 
              AND (start_date IS NULL OR start_date <= CURDATE()) 
              AND (end_date IS NULL OR end_date >= CURDATE())
        """
        policy = DB.fetch_one(policy_sql, (policy_id,))
        if not policy:
            return False, "优惠政策不存在或已过期"

        # 2. 查询该政策的所有条件
        cond_sql = """
            SELECT field_name, operator, condition_value 
            FROM discount_conditions 
            WHERE policy_id = %s
        """
        conditions = DB.fetch_all(cond_sql, (policy_id,))
        if not conditions:
            # 无条件的优惠，直接生效
            return True, float(policy["discount_rate"])

        # 3. 查询客户信息
        cust_sql = "SELECT * FROM customers WHERE customer_id = %s"
        customer_info = DB.fetch_one(cust_sql, (customer_id,))
        if not customer_info:
            return False, "客户信息不存在"

        # 4. 逐个校验条件（补充=运算符的判断）
        for cond in conditions:
            field = cond["field_name"]
            operator = cond["operator"].strip()  # 去除空格，避免运算符格式问题
            condition_value = cond["condition_value"].strip()

            # 获取客户字段值，统一格式
            cust_value = customer_info.get(field)
            if cust_value is None:
                return False, f"客户缺少{field}信息，无法享受该优惠"
            # 统一转换为字符串（兼容字符串/数值类型的等值匹配）
            cust_value_str = str(cust_value).strip().lower()
            condition_value_str = condition_value.strip().lower()

            # 按运算符分类校验
            if operator == "=":
                # 等值匹配（核心补充）
                if cust_value_str != condition_value_str:
                    return False, f"客户{field}={cust_value}，不符合条件{operator}{condition_value}"
            elif operator == ">":
                # 数值比较（需转换为Decimal）
                try:
                    cust_val_num = Decimal(cust_value_str)
                    cond_val_num = Decimal(condition_value_str)
                    if not (cust_val_num > cond_val_num):
                        return False, f"客户{field}={cust_value}，不符合条件{operator}{condition_value}"
                except:
                    return False, f"{field}字段值非数值类型，无法执行{operator}运算"
            elif operator == ">=":
                try:
                    cust_val_num = Decimal(cust_value_str)
                    cond_val_num = Decimal(condition_value_str)
                    if not (cust_val_num >= cond_val_num):
                        return False, f"客户{field}={cust_value}，不符合条件{operator}{condition_value}"
                except:
                    return False, f"{field}字段值非数值类型，无法执行{operator}运算"
            elif operator == "<":
                try:
                    cust_val_num = Decimal(cust_value_str)
                    cond_val_num = Decimal(condition_value_str)
                    if not (cust_val_num < cond_val_num):
                        return False, f"客户{field}={cust_value}，不符合条件{operator}{condition_value}"
                except:
                    return False, f"{field}字段值非数值类型，无法执行{operator}运算"
            elif operator == "<=":
                try:
                    cust_val_num = Decimal(cust_value_str)
                    cond_val_num = Decimal(condition_value_str)
                    if not (cust_val_num <= cond_val_num):
                        return False, f"客户{field}={cust_value}，不符合条件{operator}{condition_value}"
                except:
                    return False, f"{field}字段值非数值类型，无法执行{operator}运算"
            else:
                # 未支持的运算符（兜底）
                return False, f"不支持的运算符{operator}"

        # 所有条件满足，返回折扣率
        return True, float(policy["discount_rate"])

    except Exception as e:
        print(f"优惠条件校验异常：{str(e)}")
        return False, f"校验优惠条件出错：{str(e)}"
