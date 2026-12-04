"""测试环境隔离：禁止真实模型调用，并降低密码哈希成本。"""
import os

os.environ["LLM_API_KEY"] = ""
os.environ["LLM_BASE_URL"] = "https://api.deepseek.com/v1"
os.environ["LLM_MODEL"] = "deepseek-chat"

import auth  # noqa: E402

# 生产环境仍使用 210000 轮；测试中只需验证流程，不追求抗暴力破解强度。
auth.PBKDF2_ROUNDS = 1000
