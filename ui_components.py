# ui_components.py
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QGridLayout, QLabel, QPushButton, QSpacerItem, QSizePolicy,
    QHBoxLayout, QSlider, QListWidget, QColorDialog, QInputDialog, QLineEdit, QSpinBox, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject, pyqtSlot
from PyQt6.QtGui import QPalette, QColor, QPixmap, QBrush, QPainter
import base64
# --- 带数值显示的滑块控件 ---
class ValueSlider(QWidget):
    valueChanged = pyqtSignal(int)
    def __init__(self, min_val, max_val, default_val=0, label="", parent=None):
        super().__init__(parent)
        self.min_val = min_val
        self.max_val = max_val
        self.label = label
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        # 标签
        if self.label:
            self.label_widget = QLabel(self.label)
            self.label_widget.setFixedWidth(60)
            layout.addWidget(self.label_widget)
        # 滑块
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(min_val, max_val)
        self.slider.setValue(default_val)
        self.slider.setFixedHeight(20)
        layout.addWidget(self.slider)
        # 数值显示和输入框
        self.spin_box = QSpinBox()
        self.spin_box.setRange(min_val, max_val)
        self.spin_box.setValue(default_val)
        self.spin_box.setFixedWidth(60)
        layout.addWidget(self.spin_box)
        # 连接信号
        self.slider.valueChanged.connect(self._on_slider_changed)
        self.spin_box.valueChanged.connect(self._on_spinbox_changed)
    def _on_slider_changed(self, value):
        self.spin_box.blockSignals(True)
        self.spin_box.setValue(value)
        self.spin_box.blockSignals(False)
        self.valueChanged.emit(value)
    def _on_spinbox_changed(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(value)
        self.slider.blockSignals(False)
        self.valueChanged.emit(value)
    def value(self):
        return self.slider.value()
    def setValue(self, value):
        self.slider.setValue(value)
        self.spin_box.setValue(value)
# --- 透明背景图案辅助函数 ---
def create_transparent_pattern(size=16):
    """创建一个模拟透明背景的 QPixmap"""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(211, 211, 211))
    painter = QPainter(pixmap)
    painter.setBrush(QBrush(QColor(255, 255, 255)))
    painter.drawRect(0, 0, size//2, size//2)
    painter.drawRect(size//2, size//2, size//2, size//2)
    painter.end()
    return pixmap
# --- 左侧工具面板 ---
class ToolPanel(QFrame):
    tool_selected = pyqtSignal(str)
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setFixedWidth(100)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setup_ui()
        self.selected_button = None
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(1)
        title_label = QLabel("工具")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet(
            "font-weight: bold; color: white; background-color: #3d3d3d; padding: 0px; border-radius: 2px;"
        )
        title_label.setFixedHeight(20)
        layout.addWidget(title_label)
        tools_layout = QGridLayout()
        tools_layout.setSpacing(2)
        tools = [
            ("选择", "select", "↖"),
            ("移动", "move", "✥"),
            ("套索", "lasso", "✂"),
            ("魔棒", "magic_wand", "wand"),
            ("裁剪", "crop", "□"),
            ("吸管", "picker", "💧"),
            ("画笔", "brush", "🖌"),
            ("橡皮擦", "eraser", "🧽"),
            ("文字", "text", "T"),
            ("渐变", "gradient", "🌈"),
            ("钢笔", "pen", "✒"),
            ("形状", "shape", "◆"),
            ("填充", "fill", "🪣"),
            ("模糊", "blur_tool", "🌫"),
            ("锐化", "sharpen_tool", "🔪"),
            ("涂抹", "smudge", "👆"),
            ("减淡", "dodge", "☀"),
            ("加深", "burn", "🌙"),
        ]
        for i, (name, tool_id, icon) in enumerate(tools):
            btn = QPushButton(icon)
            btn.setObjectName(f"tool_button_{tool_id}")
            btn.setFixedSize(44, 44)
            btn.setStyleSheet(self.get_button_style())
            btn.clicked.connect(lambda checked, t=tool_id: self.select_tool(t))
            row = i // 2
            col = i % 2
            tools_layout.addWidget(btn, row, col)
        layout.addLayout(tools_layout)
        spacer = QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        layout.addItem(spacer)
    def get_button_style(self, selected=False):
        if selected:
            return (
                "QPushButton {"
                "   background-color: #5d5d5d;"
                "   color: white;"
                "   border: 2px solid #ffffff;"
                "   font-size: 16px;"
                "   border-radius: 4px;"
                "}"
                "QPushButton:hover {"
                "   background-color: #6d6d6d;"
                "}"
            )
        else:
            return (
                "QPushButton {"
                "   background-color: #4d4d4d;"
                "   color: white;"
                "   border: 1px solid #5d5d5d;"
                "   font-size: 16px;"
                "   border-radius: 4px;"
                "}"
                "QPushButton:hover {"
                "   background-color: #5d5d5d;"
                "}"
            )
    def select_tool(self, tool_id):
        if self.selected_button:
            self.selected_button.setStyleSheet(self.get_button_style(selected=False))
        for child in self.findChildren(QPushButton):
            if child.objectName() == f"tool_button_{tool_id}":
                child.setStyleSheet(self.get_button_style(selected=True))
                self.selected_button = child
                break
        self.tool_selected.emit(tool_id)
# --- 右侧属性面板 ---
class PropertyPanel(QFrame):
    size_changed = pyqtSignal(int)
    opacity_changed = pyqtSignal(int)
    foreground_color_changed = pyqtSignal(QColor)
    background_color_changed = pyqtSignal(QColor)
    brightness_changed = pyqtSignal(int)
    contrast_changed = pyqtSignal(int)
    saturation_changed = pyqtSignal(int)
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setFixedWidth(250)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setup_ui()
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        # --- 工具属性 ---
        tool_props_gb = QFrame()
        tool_props_gb.setFrameShape(QFrame.Shape.StyledPanel)
        tool_props_layout = QVBoxLayout(tool_props_gb)
        tool_props_layout.setContentsMargins(5, 5, 5, 5)
        tool_props_layout.setSpacing(5)
        title_label = QLabel("工具属性")
        title_label.setStyleSheet("font-weight: bold; color: white; background-color: #3d3d3d; padding: 2px; border-radius: 2px;")
        title_label.setFixedHeight(20)
        tool_props_layout.addWidget(title_label)
        # 大小 (使用 ValueSlider)
        self.size_slider = ValueSlider(1, 100, 10, "大小:")
        self.size_slider.valueChanged.connect(self.on_size_changed)
        tool_props_layout.addWidget(self.size_slider)
        # 不透明度 (使用 ValueSlider)
        self.opacity_slider = ValueSlider(0, 100, 100, "不透明度:")
        self.opacity_slider.valueChanged.connect(self.on_opacity_changed)
        tool_props_layout.addWidget(self.opacity_slider)
        # 颜色选择
        color_layout = QHBoxLayout()
        # 前景色标签和按钮
        fg_layout = QHBoxLayout()
        fg_layout.addWidget(QLabel("前景色:"))
        self.fg_button = QPushButton()
        self.fg_button.setFixedSize(30, 30)
        self.fg_button.setStyleSheet(f"background-color: white; border: 1px solid #5d5d5d;")
        self.fg_button.clicked.connect(self.choose_foreground_color)
        fg_layout.addWidget(self.fg_button)
        color_layout.addLayout(fg_layout)

        # 背景色标签和按钮
        bg_layout = QHBoxLayout()
        bg_layout.addWidget(QLabel("背景色:"))
        self.bg_button = QPushButton()
        self.bg_button.setFixedSize(30, 30)
        self.bg_button.setStyleSheet(f"background-color: black; border: 1px solid #5d5d5d;")
        self.bg_button.clicked.connect(self.choose_background_color) # Added click connection
        bg_layout.addWidget(self.bg_button)
        color_layout.addLayout(bg_layout)

        color_layout.addStretch() # Add stretch to push buttons to the left
        tool_props_layout.addLayout(color_layout)
        # 快速颜色选择 (最后一个固定为透明色)
        quick_colors_layout = QHBoxLayout()
        # 前8个固定颜色
        quick_colors = ['#ffffff', '#000000', '#ff0000', '#00ff00', '#0000ff', '#ffff00', '#ff00ff', '#00ffff']
        for color in quick_colors:
            btn = QPushButton()
            btn.setFixedSize(20, 20)
            btn.setStyleSheet(f"background-color: {color}; border: 1px solid #5d5d5d;")
            btn.clicked.connect(lambda checked, c=color: self.set_foreground_color(c))
            quick_colors_layout.addWidget(btn)
        # 最后一个固定为透明色按钮
        transparent_btn = QPushButton()
        transparent_btn.setFixedSize(20, 20)
        transparent_btn.setStyleSheet(
            "QPushButton {"
            "   border: 1px solid #5d5d5d;"
            "   color: #5d5d5d;"
            "   background-color: #e0e0e0;"
            "}"
            "QPushButton:hover {"
            "   background-color: #5d5d5d;"
            "   color: white;"
            "}"
        )
        transparent_pixmap = create_transparent_pattern(20)
        palette = transparent_btn.palette()
        palette.setBrush(transparent_btn.backgroundRole(), QBrush(transparent_pixmap))
        transparent_btn.setPalette(palette)
        transparent_btn.setAutoFillBackground(True)
        transparent_btn.clicked.connect(lambda checked: self.set_foreground_color(None, is_transparent=True))
        quick_colors_layout.addWidget(transparent_btn)
        tool_props_layout.addLayout(quick_colors_layout)
        layout.addWidget(tool_props_gb)
        # --- 图像调整 ---
        adjust_gb = QFrame()
        adjust_gb.setFrameShape(QFrame.Shape.StyledPanel)
        adjust_layout = QVBoxLayout(adjust_gb)
        adjust_layout.setContentsMargins(5, 5, 5, 5)
        adjust_layout.setSpacing(5)
        title_label = QLabel("图像调整")
        title_label.setStyleSheet("font-weight: bold; color: white; background-color: #3d3d3d; padding: 2px; border-radius: 2px;")
        title_label.setFixedHeight(20)
        adjust_layout.addWidget(title_label)
        # 使用 ValueSlider 替换原有的调整滑块
        self.brightness_slider = ValueSlider(-100, 100, 0, "亮度:")
        self.brightness_slider.valueChanged.connect(lambda value: self.brightness_changed.emit(value))
        adjust_layout.addWidget(self.brightness_slider)
        self.contrast_slider = ValueSlider(-100, 100, 0, "对比度:")
        self.contrast_slider.valueChanged.connect(lambda value: self.contrast_changed.emit(value))
        adjust_layout.addWidget(self.contrast_slider)
        self.saturation_slider = ValueSlider(-100, 100, 0, "饱和度:")
        self.saturation_slider.valueChanged.connect(lambda value: self.saturation_changed.emit(value))
        adjust_layout.addWidget(self.saturation_slider)
        layout.addWidget(adjust_gb)
        # --- 滤镜效果 ---
        filter_gb = QFrame()
        filter_gb.setFrameShape(QFrame.Shape.StyledPanel)
        filter_layout = QVBoxLayout(filter_gb)
        filter_layout.setContentsMargins(5, 5, 5, 5)
        filter_layout.setSpacing(2)
        title_label = QLabel("滤镜效果")
        title_label.setStyleSheet("font-weight: bold; color: white; background-color: #3d3d3d; padding: 2px; border-radius: 2px;")
        title_label.setFixedHeight(20)
        filter_layout.addWidget(title_label)
        filters = ["高斯模糊", "运动模糊", "锐化", "浮雕", "马赛克"]
        for filter_name in filters:
            btn = QPushButton(filter_name)
            btn.setStyleSheet(
                "QPushButton {"
                "   background-color: #4d4d4d;"
                "   color: white;"
                "   border: 1px solid #5d5d5d;"
                "   padding: 2px;"
                "}"
                "QPushButton:hover {"
                "   background-color: #5d5d5d;"
                "}"
            )
            btn.clicked.connect(lambda checked, name=filter_name: self.controller.apply_filter(name))
            filter_layout.addWidget(btn)
        layout.addWidget(filter_gb)
    def on_size_changed(self, value: int):
        self.size_changed.emit(value)
    def on_opacity_changed(self, value: int):
        self.opacity_changed.emit(value)
    def choose_foreground_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.fg_button.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #5d5d5d;")
            self.foreground_color_changed.emit(color)
    def choose_background_color(self): # New method for background color
        color = QColorDialog.getColor()
        if color.isValid():
            self.bg_button.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #5d5d5d;")
            self.background_color_changed.emit(color)
    def set_foreground_color(self, color, is_transparent=False):
        if is_transparent:
            self.controller.status_updated.emit("已选择透明色")
        else:
            if hasattr(self, 'fg_button') and color:
                self.fg_button.setStyleSheet(f"background-color: {color}; border: 1px solid #5d5d5d;")
                self.foreground_color_changed.emit(QColor(color))
# --- 右侧图层面板 ---
class LayerPanel(QFrame):
    layer_added = pyqtSignal(str)
    layer_removed = pyqtSignal(int)
    layer_toggled = pyqtSignal(int, bool)
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setFixedWidth(250)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setup_ui()
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        title_label = QLabel("图层")
        title_label.setStyleSheet("font-weight: bold; color: white; background-color: #3d3d3d; padding: 2px; border-radius: 2px;")
        title_label.setFixedHeight(20)
        layout.addWidget(title_label)
        self.layer_list = QListWidget()
        self.layer_list.addItems(["背景", "图层 1"])
        for i in range(self.layer_list.count()):
            item = self.layer_list.item(i)
            item.setCheckState(Qt.CheckState.Checked)
        layout.addWidget(self.layer_list)
        layer_buttons_layout = QHBoxLayout()
        add_btn = QPushButton("+")
        add_btn.setFixedSize(30, 30)
        add_btn.setStyleSheet(self.get_button_style())
        add_btn.clicked.connect(self.add_layer)
        del_btn = QPushButton("−")
        del_btn.setFixedSize(30, 30)
        del_btn.setStyleSheet(self.get_button_style())
        del_btn.clicked.connect(self.remove_layer)
        up_btn = QPushButton("↑")
        up_btn.setFixedSize(30, 30)
        up_btn.setStyleSheet(self.get_button_style())
        up_btn.clicked.connect(self.move_layer_up)
        down_btn = QPushButton("↓")
        down_btn.setFixedSize(30, 30)
        down_btn.setStyleSheet(self.get_button_style())
        down_btn.clicked.connect(self.move_layer_down)
        layer_buttons_layout.addWidget(add_btn)
        layer_buttons_layout.addWidget(del_btn)
        layer_buttons_layout.addWidget(up_btn)
        layer_buttons_layout.addWidget(down_btn)
        layer_buttons_layout.addStretch()
        layout.addLayout(layer_buttons_layout)
        self.layer_list.itemChanged.connect(self.on_layer_item_changed)
    def get_button_style(self):
        return (
            "QPushButton {"
            "   background-color: #4d4d4d;"
            "   color: white;"
            "   border: 1px solid #5d5d5d;"
            "   border-radius: 4px;"
            "   font-weight: bold;"
            "}"
            "QPushButton:hover {"
            "   background-color: #5d5d5d;"
            "}"
            "QPushButton:pressed {"
            "   background-color: #3d3d5d;"
            "}"
        )
    def add_layer(self):
        layer_name, ok = QInputDialog.getText(self, "添加图层", "图层名称:")
        if ok and layer_name:
            self.layer_list.addItem(layer_name)
            item = self.layer_list.item(self.layer_list.count() - 1)
            item.setCheckState(Qt.CheckState.Checked)
            self.layer_added.emit(layer_name)
    def remove_layer(self):
        current_row = self.layer_list.currentRow()
        if current_row >= 0:
            item = self.layer_list.takeItem(current_row)
            if item:
                self.layer_removed.emit(current_row)
    def move_layer_up(self):
        current_row = self.layer_list.currentRow()
        if current_row > 0:
            item = self.layer_list.takeItem(current_row)
            self.layer_list.insertItem(current_row - 1, item)
            self.layer_list.setCurrentRow(current_row - 1)
    def move_layer_down(self):
        current_row = self.layer_list.currentRow()
        if current_row < self.layer_list.count() - 1:
            item = self.layer_list.takeItem(current_row)
            self.layer_list.insertItem(current_row + 1, item)
            self.layer_list.setCurrentRow(current_row + 1)
    def on_layer_item_changed(self, item):
        row = self.layer_list.row(item)
        visible = item.checkState() == Qt.CheckState.Checked
        self.layer_toggled.emit(row, visible)
# --- 画布 ---
class Canvas(QFrame):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.controller.canvas = self
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("background-color: #2d2d2d;")
        self.setMinimumSize(400, 300)
        self.setMouseTracking(True)
    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter, QPixmap
        painter = QPainter(self)
        current_image = self.controller.get_current_image()
        if current_image:
            pixmap = QPixmap.fromImage(current_image)
            painter.drawPixmap(0, 0, pixmap.width(), pixmap.height(), pixmap)
        if self.controller.temp_pixmap:
            painter.drawPixmap(0, 0, self.controller.temp_pixmap)
    def mousePressEvent(self, event):
        self.controller.on_canvas_mouse_press(event)
    def mouseMoveEvent(self, event):
        self.controller.on_canvas_mouse_move(event)
    def mouseReleaseEvent(self, event):
        self.controller.on_canvas_mouse_release(event)
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.controller.on_canvas_resize(event)
# --- 深色主题样式 ---
DARK_THEME_STYLE = """
QMainWindow, QWidget {
    background-color: #2b2b2b;
    color: #ffffff;
}
QMdiArea {
    background-color: #2d2d2d;
}
QMenuBar {
    background-color: #3c3c3c;
    color: #ffffff;
    border-bottom: 1px solid #1b1b1b;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 8px;
}
QMenuBar::item:selected {
    background: #555555;
}
QMenuBar::item:pressed {
    background: #666666;
}
QMenu {
    background-color: #3c3c3c;
    color: #ffffff;
    border: 1px solid #1b1b1b;
}
QMenu::item {
    padding: 4px 20px;
}
QMenu::item:selected {
    background-color: #555555;
}
QMenu::separator {
    height: 1px;
    background: #1b1b1b;
}
QToolBar {
    background-color: #3c3c3c;
    border: 1px solid #1b1b1b;
    padding: 2px;
    spacing: 2px;
}
QToolBar::separator {
    background: #1b1b1b;
    width: 1px;
    margin: 2px;
}
QStatusBar {
    background-color: #3c3c3c;
    color: #ffffff;
    border-top: 1px solid #1b1b1b;
}
QLabel {
    color: #ffffff;
}
QSlider::groove:horizontal {
    border: 1px solid #555;
    height: 8px;
    background: #3c3c3c;
    margin: 2px 0;
}
QSlider::handle:horizontal {
    background: #5d5d5d;
    border: 1px solid #555;
    width: 18px;
    margin: -2px 0;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #5d5d5d;
    border: 1px solid #555;
    height: 8px;
    border-radius: 4px;
}
QSlider::add-page:horizontal {
    background: #2d2d2d;
    border: 1px solid #555;
    height: 8px;
    border-radius: 4px;
}
QPushButton {
    background-color: #4d4d4d;
    color: white;
    border: 1px solid #5d5d5d;
    padding: 4px;
    border-radius: 4px;
}
QPushButton:hover {
    background-color: #5d5d5d;
}
QPushButton:pressed {
    background-color: #3d3d5d;
}
QListWidget {
    background-color: #3c3c3c;
    border: 1px solid #5d5d5d;
    color: #ffffff;
}
QListWidget::item {
    padding: 2px;
}
QListWidget::item:selected {
    background-color: #555555;
}
/* 添加对 ValueSlider 中控件的样式支持 */
ValueSlider QLabel {
    color: #ffffff;
    min-width: 60px;
}
ValueSlider QSpinBox {
    background-color: #3c3c3c;
    color: #ffffff;
    border: 1px solid #5d5d5d;
    padding: 2px;
    border-radius: 2px;
}
ValueSlider QSpinBox:hover {
    border: 1px solid #6d6d6d;
}
ValueSlider QSpinBox:focus {
    border: 1px solid #4a90d9;
}
ValueSlider QSlider::groove:horizontal {
    border: 1px solid #555;
    height: 6px;
    background: #3c3c3c;
    margin: 2px 0;
    border-radius: 3px;
}
ValueSlider QSlider::handle:horizontal {
    background: #5d5d5d;
    border: 1px solid #555;
    width: 14px;
    margin: -4px 0;
    border-radius: 7px;
}
ValueSlider QSlider::sub-page:horizontal {
    background: #5d5d5d;
    border: 1px solid #555;
    height: 6px;
    border-radius: 3px;
}
ValueSlider QSlider::add-page:horizontal {
    background: #2d2d2d;
    border: 1px solid #555;
    height: 6px;
    border-radius: 3px;
}
"""
