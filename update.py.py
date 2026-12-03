from datetime import datetime, timezone, timedelta

# 1. 统一按北京时间 (UTC+8) 计算，避免服务器时区差半天
tz_bj = timezone(timedelta(hours=8))
today = datetime.now(tz_bj).date()

# 2. 设置起点日期和初始天数
start_date = datetime(2026, 11, 14).date()
initial_days = 888

# 3. 计算剩余天数（每过 1 天少 1 天，最低到 0）
passed_days = (today - start_date).days
remaining_days = max(0, initial_days - passed_days)

# 4. 读取模板并生成最终 JSON
with open("template.json", "r", encoding="utf-8") as f:
    content = f.read()

output = content.replace("{{VIP_DAYS}}", str(remaining_days))

with open("cxelva.json", "w", encoding="utf-8") as f:
    f.write(output)

print(f"已更新：会员倒期时间 {remaining_days} 天")
