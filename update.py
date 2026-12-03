import re
from datetime import datetime, timezone, timedelta

tz_bj = timezone(timedelta(hours=8))
today = datetime.now(tz_bj).date()

start_date = datetime(2026, 11, 14).date()
initial_days = 888

passed_days = (today - start_date).days
remaining_days = max(0, initial_days - passed_days)

with open("cxelva.json", "r", encoding="utf-8") as f:
    text = f.read()

# 同时兼容 {{VIP_DAYS}}天 或 已生成的 888天 / 869天
new_text, count = re.subn(
    r"(会员倒期时间：\s*)(?:\{\{VIP_DAYS\}\}|\d+)天",
    rf"\g<1>{remaining_days}天",
    text,
)

if count == 0:
    raise ValueError("cxelva.json 中未找到 '会员倒期时间： {{VIP_DAYS}}天' 或 '会员倒期时间： 数字天'")

with open("cxelva.json", "w", encoding="utf-8") as f:
    f.write(new_text)

print(f"已更新 {count} 处：会员倒期时间 {remaining_days} 天")
