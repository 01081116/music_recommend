import matplotlib.pyplot as plt
import numpy as np

# 数据
applications = ['网络社交', '即时通信', '网络视频', '短视频', '网络支付', '网络购物', '网络新闻', '网络音乐', '网上外卖', '网络游戏']
users_2024_12 = [110111, 108133, 107018, 103953, 102891, 97443, 81100, 74795, 59231, 55727]
users_2025_6 = [110696, 109259, 108508, 106796, 102213, 97552, 80488, 72395, 56947, 58419]
internet_usage_2024_12 = [99.3, 97.6, 96.6, 93.8, 92.8, 87.9, 73.2, 67.5, 53.4, 50.3]
internet_usage_2025_6 = [98.6, 97.3, 96.7, 95.1, 91.0, 86.9, 71.7, 64.5, 50.7, 52.0]

# 设置柱形图的位置
x = np.arange(len(applications))
width = 0.35

# 创建图形和轴
fig, ax = plt.subplots(figsize=(14, 8))

# 绘制柱形图
rects1 = ax.bar(x - width/2, users_2024_12, width, label='2024.12 用户规模（万人）')
rects2 = ax.bar(x + width/2, users_2025_6, width, label='2025.6 用户规模（万人）')

# 突出显示网络音乐
ax.bar(x[7] + width/2, users_2025_6[7], width, label='2025.6 网络音乐', color='red')

# 添加标签、标题和自定义x轴刻度
ax.set_xlabel('应用')
ax.set_ylabel('用户规模（万人）')
ax.set_title('2024.12-2025.6 各类互联网应用用户规模和网民使用率')
ax.set_xticks(x)
ax.set_xticklabels(applications)
ax.legend()

# 自定义网络音乐的标签
ax.text(x[7] + width/2, users_2025_6[7] + 1000, f'{users_2025_6[7]} (突出)', ha='center', va='bottom')

# 显示图形
plt.tight_layout()
plt.show()