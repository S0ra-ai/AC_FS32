'''
:brief Semantic planner and plan executor state keys.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add semantic planning state keys
'''

'''
语义规划器是否初始化
:type bool
:values True | False
'''
KEY_SEMANTIC_PLANNER_INITIALIZED = "semantic.planner.initialized"

'''
当前语义请求 ID
:type str
:values UUID or empty
'''
KEY_SEMANTIC_CURRENT_REQUEST_ID = "semantic.current_request_id"

'''
当前计划 ID
:type str
:values UUID or empty
'''
KEY_SEMANTIC_CURRENT_PLAN_ID = "semantic.current_plan_id"

'''
当前计划状态
:type str
:values preview | accepted | rejected | running | succeeded | failed | aborted
'''
KEY_SEMANTIC_PLAN_STATUS = "semantic.plan.status"

'''
当前执行步骤 ID
:type str
:values Step ID or empty
'''
KEY_SEMANTIC_CURRENT_STEP_ID = "semantic.current_step_id"

'''
当前规划/执行模式
:type str
:values router | local_model | backend | debug
'''
KEY_SEMANTIC_MODE = "semantic.mode"

'''
最后一次语义失败原因
:type str
:values Human-readable reason
'''
KEY_SEMANTIC_LAST_FAILURE = "semantic.last_failure"

'''
计划执行器是否运行中
:type bool
:values True | False
'''
KEY_PLAN_EXECUTOR_RUNNING = "semantic.executor.running"

'''
最近一次 Action Registry 版本
:type str
:values registry version string
'''
KEY_ACTION_REGISTRY_VERSION = "semantic.action_registry.version"
