# Nexus Mind Logo 使用指南

> **版本**: 1.0.0  
> **日期**: 2026-04-20

---

## 📁 文件清单

### 主 Logo 文件

```
assets/
├── nexus-mind-logo.svg          # 主 Logo (1000x1000px)
├── nexus-mind-icon.svg          # 图标版 (200x200px)
└── nexus-mind-horizontal.svg    # 横向版 (400x120px)
```

### 使用场景

| 文件 | 尺寸 | 用途 |
|------|------|------|
| **nexus-mind-logo.svg** | 1000x1000px | GitHub 头像、网站 Logo、大图展示 |
| **nexus-mind-icon.svg** | 200x200px | favicon、小图标、头像简化版 |
| **nexus-mind-horizontal.svg** | 400x120px | 文档页眉、网站头部、横幅 |

---

## 🎨 设计说明

### 设计理念

```
🔵 蓝色大脑 - 科技蓝到智慧紫的渐变
   代表：智能、科技、创新

🟢 绿色节点 - 活力绿到科技蓝的渐变
   代表：生长、希望、活力

🟣 紫色连接线 - 半透明
   代表：连接、枢纽、Nexus
```

### 视觉元素

**三个节点**:
- 顶部节点：代表记忆引擎
- 左下节点：代表语义引擎
- 右下节点：代表知识引擎

**中央大脑**:
- 代表 Nexus 枢纽
- 三引擎汇聚于此
- 诞生智慧 (Mind)

**连接线**:
- 代表 Intelligence Connects
- 三引擎的连接
- 智慧的传递

**动态效果**:
- 节点上的小光点
- 2 秒呼吸动画
- 象征智能信号的传递

---

## 📐 使用规范

### 最小尺寸

```
数字媒体:
- 主 Logo: ≥ 100px 高度
- 图标版：≥ 24px 高度
- 横向版：≥ 60px 高度

印刷媒体:
- 主 Logo: ≥ 30mm 高度
- 图标版：≥ 10mm 高度
- 横向版：≥ 20mm 高度
```

### 安全边距

```
Logo 周围应保留至少 1/4 Logo 高度的空白区域

例如：
100px 高的 Logo → 25px 安全边距
```

### 背景使用

**浅色背景**:
```
✅ 白色 (#FFFFFF)
✅ 浅灰 (#F5F5F5)
✅ 浅蓝 (#E6F0FF)

❌ 避免使用复杂图案
❌ 避免使用高饱和度颜色
```

**深色背景**:
```
✅ 深空黑 (#0A0A0F)
✅ 深蓝 (#0A0F20)
✅ 深紫 (#0F0A20)

❌ 避免使用纯黑 (#000000)
❌ 避免使用暖色调
```

---

## 🎨 颜色规范

### 标准色值

```css
/* 科技蓝 */
--nexus-blue: #0066FF;
--nexus-blue-dark: #0052CC;
--nexus-blue-light: #3385FF;

/* 智慧紫 */
--nexus-purple: #7B68EE;
--nexus-purple-dark: #6A5ACD;
--nexus-purple-light: #9370DB;

/* 活力绿 */
--nexus-green: #00FF88;
--nexus-green-dark: #00CC6A;
--nexus-green-light: #33FF99;
```

### 渐变配置

```css
/* 大脑渐变 */
background: linear-gradient(135deg, #0066FF 0%, #7B68EE 100%);

/* 节点渐变 */
background: radial-gradient(circle, #00FF88 0%, #0066FF 100%);
```

---

## 📱 使用示例

### GitHub 头像

```
文件：nexus-mind-logo.svg
尺寸：1000x1000px
格式：SVG 或 PNG
背景：透明
```

### 网站 Logo

```
文件：nexus-mind-horizontal.svg
尺寸：400x120px
格式：SVG
位置：页面左上角
链接：指向首页
```

### Favicon

```
文件：nexus-mind-icon.svg
尺寸：64x64px (转换为 PNG)
格式：PNG
背景：透明
```

### 文档页眉

```
文件：nexus-mind-horizontal.svg
尺寸：高度 60px
格式：SVG
位置：左上角
```

### T 恤设计

```
文件：nexus-mind-logo.svg
尺寸：500x500px
格式：PNG (300DPI)
位置：胸前或背后
颜色：根据 T 恤底色调整
```

---

## ⚠️ 使用禁忌

### ❌ 不要这样做

1. **不要拉伸变形**
   ```
   ❌ 改变宽高比
   ✅ 保持 1:1 或原始比例
   ```

2. **不要改变颜色**
   ```
   ❌ 使用非品牌色
   ✅ 使用标准品牌色
   ```

3. **不要添加效果**
   ```
   ❌ 添加阴影、描边
   ✅ 使用原始设计
   ```

4. **不要旋转**
   ```
   ❌ 旋转 Logo
   ✅ 保持水平/垂直
   ```

5. **不要在复杂背景上使用**
   ```
   ❌ 照片背景
   ✅ 纯色或简单渐变
   ```

---

## 🎯 最佳实践

### 数字媒体

```
✅ 使用 SVG 格式 (可缩放)
✅ 提供@2x 和@3x 版本
✅ 确保加载速度快
✅ 添加 alt 文本
```

### 印刷媒体

```
✅ 使用矢量格式 (SVG/EPS)
✅ 确保 300DPI 以上
✅ 使用 CMYK 色彩模式
✅ 打样确认颜色
```

### 社交媒体

```
✅ 使用官方头像尺寸
✅ 保持 Logo 清晰可见
✅ 统一品牌形象
✅ 定期更新
```

---

## 📊 文件下载

### SVG 文件

- `nexus-mind-logo.svg` - 主 Logo
- `nexus-mind-icon.svg` - 图标版
- `nexus-mind-horizontal.svg` - 横向版

### PNG 文件 (待生成)

- `nexus-mind-logo-1000.png` - 1000x1000px
- `nexus-mind-logo-500.png` - 500x500px
- `nexus-mind-icon-200.png` - 200x200px
- `nexus-mind-icon-64.png` - 64x64px (favicon)

### 源文件 (待创建)

- `nexus-mind-source.ai` - Adobe Illustrator
- `nexus-mind-source.fig` - Figma
- `nexus-mind-source.sketch` - Sketch

---

## 🎨 品牌一致性

### 检查清单

使用 Logo 前，请确认：

- [ ] 使用了正确的文件
- [ ] 尺寸符合规范
- [ ] 背景合适
- [ ] 安全边距足够
- [ ] 颜色正确
- [ ] 没有变形
- [ ] 格式正确

### 审核流程

```
设计完成 → 品牌审核 → 技术审核 → 最终确认 → 发布使用
```

---

## 📞 支持与反馈

### 问题反馈

如有 Logo 使用相关问题，请：

1. 查看本文档
2. 检查品牌指南 (BRAND_GUIDELINES.md)
3. 提交 Issue: https://github.com/openclaw/nexus-mind/issues
4. 联系：support@nexusmind.ai

### 更新日志

**v1.0.0** (2026-04-20)
- 初始版本发布
- 主 Logo、图标版、横向版
- 完整使用规范

---

**🎨 Nexus Mind - Where Intelligence Connects!**

**孕育智慧 · 启迪创新**
