# 项目文件重新组织完成

## 整理内容

已将所有临时调试和测试文件移动到 `debug_tools/` 目录，保持主项目根目录的整洁。

## 目录结构

```
subway-gen/
├── 核心代码文件
│   ├── bezier_curve.py          # Bézier曲线生成引擎（已修复拐角包络线）
│   ├── rail_orientation.py      # 轨道方向推断
│   ├── image_utils.py           # PNG输出工具（支持多色）
│   ├── debug_utils.py           # 调试可视化工具
│   ├── main.py                  # 示例入口点
│   └── plot_curve.py            # 向后兼容性重新导出
│
├── 输出文件
│   └── bezier_curve.png         # 生成的曲线+包络线PNG
│
└── debug_tools/                 # 调试工具（新增）
    ├── README.md                # 调试工具使用说明
    ├── 分析脚本
    │   ├── analyze_corner.py           # 拐角分析
    │   ├── verify_all_corners.py       # 全局拐角验证
    │   └── test_corner_continuity.py   # 连续性测试
    ├── 调试脚本
    │   └── debug_envelope.py           # 包络线可视化
    ├── 文档
    │   └── CORNER_FIX_REPORT.md        # 拐角修复详细报告
    └── 输出图像
        ├── debug_envelope.png
        ├── debug_directions.png
        └── test_corner_fix.png
```

## 修改内容

### 1. 新建目录
- 创建 `debug_tools/` 目录用于存放所有调试相关文件

### 2. 移动文件
以下文件已从根目录移动到 `debug_tools/`：
- ✓ analyze_corner.py
- ✓ debug_envelope.py
- ✓ test_corner_continuity.py
- ✓ verify_all_corners.py
- ✓ CORNER_FIX_REPORT.md
- ✓ debug_envelope.png
- ✓ debug_directions.png
- ✓ test_corner_fix.png

### 3. 导入路径更新
所有调试脚本已更新以支持新的目录结构：
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
```

这允许脚本在 `debug_tools/` 子目录中正确导入父目录的模块。

### 4. 文档添加
- 新增 `debug_tools/README.md` 说明调试工具的用途和使用方法

## 使用方法

调试脚本可以从项目根目录运行：

```bash
# 分析特定拐角的包络线
python debug_tools/analyze_corner.py

# 验证所有拐角的包络线连续性
python debug_tools/verify_all_corners.py

# 测试水平到竖直的拐角连续性
python debug_tools/test_corner_continuity.py

# 可视化包络线像素生成过程
python debug_tools/debug_envelope.py
```

## 主项目结构现已清晰

✓ 所有核心功能代码集中在根目录
✓ 所有调试/测试代码集中在 `debug_tools/` 目录  
✓ 所有临时输出文件集中在 `debug_tools/` 目录
✓ 项目根目录仅保留必要的生产输出（bezier_curve.png）
