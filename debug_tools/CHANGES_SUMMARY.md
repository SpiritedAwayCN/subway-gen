## 修改总结：包络线编号系统与冲突处理重构

### 主要改变

#### 1. 包络线编号系统重构 (`bezier_curve.py` - `export_matrix()`)

**之前的方案：**
- 按 `(curve_idx, distance)` 组织包络层
- 编号方式：按排序顺序简单递增分配 `index + 2`
- 无法区分不同类型的包络线

**新的方案：**
- 按 `(curve_idx, envelope_type)` 分别管理4种包络线
- 编号公式：`base_id = curve_idx * 4 + 2`，然后加上类型偏移
- 类型偏移映射：
  - `envelope1_outer`: 0 → ID mod 4 = 2
  - `envelope1_inner`: 1 → ID mod 4 = 3
  - `envelope2_outer`: 2 → ID mod 4 = 0
  - `envelope2_inner`: 3 → ID mod 4 = 1

**示例（2条曲线）：**
```
Curve 0: envelope1_outer=2, envelope1_inner=3, envelope2_outer=4, envelope2_inner=5
Curve 1: envelope1_outer=6, envelope1_inner=7, envelope2_outer=8, envelope2_inner=9
```

所有相同类型的包络线ID的 `mod 4` 值一致，便于后续类型判断。

#### 2. Envelope2_inner 跨曲线冲突处理

**冲突场景识别：**
- 直接位置冲突：多个曲线的 envelope2_inner 在同一像素位置
- 邻近冲突：不同曲线的 envelope2_inner 在 4-邻近位置

**处理流程：**
1. 在所有包络线放置完毕后进行后处理
2. 识别所有直接位置冲突的 envelope2_inner 像素
3. 对于冲突像素，标记其 4-邻近的其他曲线 envelope2_inner 像素
4. 将所有冲突像素替换为常量 `ENVELOPE_CONFLICT_VALUE = 999`

**代码结构：**
```python
# 步骤1：识别直接冲突
envelope2_inner_conflicts: Dict[Pixel, int] = {}  # pixel -> owner_curve

# 步骤2：标记冲突像素和邻近像素
to_mark_as_conflict: Set[Pixel] = set(envelope2_inner_conflicts.keys())
for conflict_pixel, conflict_owner_curve in envelope2_inner_conflicts.items():
    # 检查4-邻近
    for neighbor in 4-neighbors:
        if neighbor is envelope2_inner from other curve:
            to_mark_as_conflict.add(neighbor)

# 步骤3：应用冲突标记
for x, y in to_mark_as_conflict:
    matrix[y][x] = ENVELOPE_CONFLICT_VALUE
```

#### 3. 代码清理

**删除的调试输出：**
- `bezier_curve.py` line 233: 删除了 `"Generating second-distance envelopes"` 的print语句
- `envelope_generator.py` line 50: 删除了 `"Starting envelope walk at"` 的print语句

### 验证测试结果

✅ **单曲线编号验证** (`verify_numbering.py`)
- 期望ID: {2, 3, 4, 5}
- 实际ID: {2, 3, 4, 5}
- 所有mod4一致性检查通过

✅ **多曲线编号验证** (`test_multi_curve.py`)
- 2条曲线生成ID: {2, 3, 4, 5, 6, 7, 8, 9}
- 所有mod4映射正确
- Curve 0和Curve 1的编号独立且正确

✅ **功能测试** (`main.py`)
- 系统成功执行，无错误
- 输出文件正常生成

### 关键设计决策

1. **Mod4一致性** - 便于后续通过 `id % 4` 快速判断包络线类型
2. **每曲线独立编号** - 确保多曲线场景中编号不冲突
3. **999冲突标记** - 明确区分冲突区域，便于可视化和调试
4. **延迟冲突处理** - 所有放置完毕后统一处理，避免动态标记错乱

### 文件变更清单

- `bezier_curve.py`: 完全重写 `export_matrix()` 方法
- `envelope_generator.py`: 删除debug print语句
- `verify_numbering.py`: 新增单曲线验证脚本
- `test_multi_curve.py`: 新增多曲线验证脚本
