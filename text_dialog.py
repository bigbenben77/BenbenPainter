# text_dialog.py(重构) - 支持文字属性编辑和透明色 - 完整修复版
from PyQt6.QtCore import Qt, pyqtSignal, QPoint, QRect, QTimer, QRectF
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QCursor, QTransform, QFontMetrics, QPixmap, QIcon, QPolygonF
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, 
    QSpinBox, QPushButton, QCheckBox, QFontComboBox, QColorDialog, QLineEdit,
    QFrame, QGridLayout, QWidget, QSizePolicy, QApplication, QSlider
)
import math


class TextEditWidget(QFrame):
    """文字编辑控件 - 支持旋转缩放和透明色"""
    
    text_edited = pyqtSignal(str, QFont, QColor, float, float)  # 文字、字体、颜色、缩放、旋转
    text_committed = pyqtSignal(str, QFont, QColor, float, float)  # 提交信号
    
    def __init__(self, initial_text="", initial_font=None, initial_color=None, parent=None):
        super().__init__(parent)
        
        self.text = initial_text if initial_text else "示例文字"
        self.font = initial_font if initial_font else QFont("Arial", 24)
        self.color = initial_color if initial_color else QColor("black")
        
        # 变换参数
        self.scale_factor = 1.0
        self.rotation_angle = 0.0
        self.translation = QPoint(0, 0)
        
        # 编辑状态
        self.is_editing = False
        self.is_moving = False
        self.is_scaling = False
        self.is_rotating = False
        self.is_dragging = False
        
        # 控制点
        self.scale_handle_rect = None
        self.rotate_handle_rect = None
        self.text_rect = None
        
        # 鼠标状态
        self.last_mouse_pos = QPoint(0, 0)
        self.original_scale = 1.0
        self.original_angle = 0.0
        self.original_translation = QPoint(0, 0)
        
        # 棋盘格缓存
        self.checker_pattern = None
        
        # 自动提交计时器
        self.auto_commit_timer = QTimer(self)
        self.auto_commit_timer.timeout.connect(self._auto_commit)
        self.auto_commit_timer.setInterval(100)  # 100ms自动提交
        
        # 设置样式
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised)
        self.setStyleSheet("background-color: white; border: 1px solid #ccc;")
        self.setMinimumSize(400, 300)
        
        # 设置鼠标跟踪
        self.setMouseTracking(True)
        
        # 更新文字矩形
        self._update_text_rect()
    
    def _create_checker_pattern(self):
        """创建棋盘格图案"""
        size = 16
        pixmap = QPixmap(size, size)
        pixmap.fill(QColor(200, 200, 200))
        
        painter = QPainter(pixmap)
        painter.fillRect(0, 0, size//2, size//2, QColor(150, 150, 150))
        painter.fillRect(size//2, size//2, size//2, size//2, QColor(150, 150, 150))
        painter.end()
        
        return pixmap
    
    def _update_text_rect(self):
        """更新文字矩形"""
        # 使用QFontMetrics直接计算文字大小
        metrics = QFontMetrics(self.font)
        
        text_width = metrics.horizontalAdvance(self.text)
        text_height = metrics.height()
        
        # 计算中心位置
        center_x = self.width() // 2
        center_y = self.height() // 2
        
        # 创建文字矩形
        self.text_rect = QRect(
            center_x - text_width // 2,
            center_y - text_height // 2,
            text_width,
            text_height
        )
        
        # 更新控制点矩形
        self._update_handle_rects()
    
    def _update_handle_rects(self):
        """更新控制点矩形"""
        if not self.text_rect:
            return
        
        # 根据文字大小自适应手柄大小
        handle_size = max(8, min(16, min(self.text_rect.width(), self.text_rect.height()) // 10))
        
        # 缩放手柄(右下角)
        self.scale_handle_rect = QRect(
            self.text_rect.x() + self.text_rect.width() - handle_size,
            self.text_rect.y() + self.text_rect.height() - handle_size,
            handle_size * 2, handle_size * 2
        )
        
        # 旋转手柄(右上角)
        self.rotate_handle_rect = QRect(
            self.text_rect.x() + self.text_rect.width() - handle_size,
            self.text_rect.y() - handle_size,
            handle_size * 2, handle_size * 2
        )
    
    def paintEvent(self, event):
        """绘制事件"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        
        # 绘制背景
        painter.fillRect(self.rect(), QColor(255, 255, 255))
        
        if not self.text:
            # 绘制提示文字
            painter.setPen(QColor(200, 200, 200))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "在此编辑文字")
            return
        
        # 保存当前状态
        painter.save()
        
        # 计算变换后的矩形
        transformed_rect = self._get_transformed_rect()
        
        # 绘制虚线框（在变换后）
        if self.is_editing:
            painter.setPen(QPen(QColor(0, 150, 255), 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(transformed_rect)
        
        # 应用变换
        if self.rotation_angle != 0 or self.scale_factor != 1.0:
            center_x = self.text_rect.x() + self.text_rect.width() // 2
            center_y = self.text_rect.y() + self.text_rect.height() // 2
            
            # 应用平移
            painter.translate(self.translation)
            
            # 应用旋转和缩放
            painter.translate(center_x, center_y)
            painter.rotate(self.rotation_angle)
            painter.scale(self.scale_factor, self.scale_factor)
            painter.translate(-center_x, -center_y)
        
        # 绘制文字背景（编辑状态时）
        if self.is_editing:
            # 半透明背景
            painter.setBrush(QBrush(QColor(255, 255, 200, 50)))
            painter.setPen(QPen(QColor(0, 150, 255), 1, Qt.PenStyle.DashLine))
            painter.drawRect(self.text_rect)
        
        # 绘制文字（支持透明色）
        painter.setFont(self.font)
        
        # 检查颜色是否透明
        if self.color.alpha() == 0:
            # 对于透明色，使用棋盘格背景
            if self.checker_pattern is None:
                self.checker_pattern = self._create_checker_pattern()
            
            # 绘制棋盘格背景
            painter.save()
            painter.setClipRect(self.text_rect)
            painter.drawTiledPixmap(self.text_rect, self.checker_pattern)
            painter.restore()
            
            # 绘制文字轮廓
            painter.setPen(QPen(QColor(0, 0, 0, 100), 1))
            painter.drawText(self.text_rect, Qt.AlignmentFlag.AlignCenter, self.text)
        elif self.color.alpha() < 255:
            # 对于半透明颜色，绘制棋盘格背景
            if self.checker_pattern is None:
                self.checker_pattern = self._create_checker_pattern()
            
            # 绘制棋盘格背景
            painter.save()
            painter.setClipRect(self.text_rect)
            painter.drawTiledPixmap(self.text_rect, self.checker_pattern)
            painter.restore()
            
            # 绘制半透明文字
            painter.setOpacity(self.color.alpha() / 255.0)
            painter.setPen(self.color)
            painter.drawText(self.text_rect, Qt.AlignmentFlag.AlignCenter, self.text)
        else:
            # 完全不透明颜色
            painter.setPen(self.color)
            painter.drawText(self.text_rect, Qt.AlignmentFlag.AlignCenter, self.text)
        
        # 恢复状态
        painter.restore()
        
        # 绘制控制点（编辑状态时）
        if self.is_editing:
            self._draw_handles(painter)
    
    def _draw_handles(self, painter):
        """绘制控制点"""
        if not self.text_rect:
            return
        
        painter.save()
        
        # 应用相同的变换
        center_x = self.text_rect.x() + self.text_rect.width() // 2
        center_y = self.text_rect.y() + self.text_rect.height() // 2
        
        # 平移
        painter.translate(self.translation)
        
        # 旋转
        painter.translate(center_x, center_y)
        painter.rotate(self.rotation_angle)
        painter.translate(-center_x, -center_y)
        
        # 缩放
        painter.translate(center_x, center_y)
        painter.scale(self.scale_factor, self.scale_factor)
        painter.translate(-center_x, -center_y)
        
        # 更新手柄位置
        self._update_handle_rects()
        
        # 绘制缩放手柄
        if self.scale_handle_rect:
            painter.setBrush(QBrush(QColor(0, 150, 255)))
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            painter.drawRect(self.scale_handle_rect)
            
            # 绘制缩放图标（对角线）
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            painter.drawLine(
                self.scale_handle_rect.x() + 4,
                self.scale_handle_rect.y() + 4,
                self.scale_handle_rect.x() + self.scale_handle_rect.width() - 4,
                self.scale_handle_rect.y() + self.scale_handle_rect.height() - 4
            )
        
        # 绘制旋转手柄
        if self.rotate_handle_rect:
            painter.setBrush(QBrush(QColor(0, 150, 255)))
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            painter.drawRect(self.rotate_handle_rect)
            
            # 绘制旋转图标（圆弧和箭头）
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            center = self.rotate_handle_rect.center()
            radius = self.rotate_handle_rect.width() // 2 - 2
            
            # 绘制圆弧
            painter.drawArc(
                self.rotate_handle_rect.adjusted(2, 2, -2, -2),
                30 * 16, 300 * 16
            )
            
            # 绘制箭头
            angle = 30  # 起始角度
            arrow_x = center.x() + radius * math.cos(math.radians(angle))
            arrow_y = center.y() - radius * math.sin(math.radians(angle))
            
            arrow_size = 3
            painter.drawLine(
                int(arrow_x), int(arrow_y),
                int(arrow_x - arrow_size), int(arrow_y - arrow_size)
            )
            painter.drawLine(
                int(arrow_x), int(arrow_y),
                int(arrow_x + arrow_size), int(arrow_y - arrow_size)
            )
        
        painter.restore()
        
        # 更新光标
        self._update_cursor()
    
    def _update_cursor(self):
        """更新光标"""
        cursor_pos = self.mapFromGlobal(QCursor.pos())
        
        if self.scale_handle_rect and self.scale_handle_rect.contains(cursor_pos):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif self.rotate_handle_rect and self.rotate_handle_rect.contains(cursor_pos):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        elif self.text_rect and self.text_rect.contains(cursor_pos):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
    
    def _get_transformed_rect(self):
        """获取应用变换后的矩形"""
        if not self.text_rect:
            return QRect()
        
        # 创建变换
        transform = QTransform()
        
        # 计算中心点
        center_x = self.text_rect.x() + self.text_rect.width() // 2
        center_y = self.text_rect.y() + self.text_rect.height() // 2
        
        # 应用变换
        transform.translate(self.translation.x(), self.translation.y())
        transform.translate(center_x, center_y)
        transform.rotate(self.rotation_angle)
        transform.scale(self.scale_factor, self.scale_factor)
        transform.translate(-center_x, -center_y)
        
        # 应用变换到矩形
        polygon = QPolygonF(QRectF(self.text_rect))
        transformed_polygon = transform.map(polygon)
        
        return transformed_polygon.boundingRect().toRect()
    
    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            
            # 检查是否在控制点上
            if self.scale_handle_rect and self.scale_handle_rect.contains(pos):
                self.is_scaling = True
                self.last_mouse_pos = pos
                self.original_scale = self.scale_factor
                self.auto_commit_timer.start()
            elif self.rotate_handle_rect and self.rotate_handle_rect.contains(pos):
                self.is_rotating = True
                self.last_mouse_pos = pos
                self.original_angle = self.rotation_angle
                self.auto_commit_timer.start()
            elif self.text_rect and self.text_rect.contains(pos):
                self.is_moving = True
                self.last_mouse_pos = pos
                self.original_translation = self.translation
                self.auto_commit_timer.start()
            else:
                # 点击外部区域 - 提交文字
                self._commit_text()
                return
            
            self.is_editing = True
            self.is_dragging = True
            self.update()
    
    def mouseMoveEvent(self, event):
        """鼠标移动事件"""
        pos = event.pos()
        
        if self.is_scaling:
            # 处理缩放
            dx = pos.x() - self.last_mouse_pos.x()
            dy = pos.y() - self.last_mouse_pos.y()
            
            # 使用对角线距离计算缩放
            distance = math.sqrt(dx*dx + dy*dy)
            scale_delta = distance / 100.0
            
            # 根据移动方向确定缩放方向
            if dx + dy > 0:
                self.scale_factor = self.original_scale * (1.0 + scale_delta)
            else:
                self.scale_factor = self.original_scale * (1.0 - scale_delta)
            
            self.scale_factor = max(0.1, min(self.scale_factor, 5.0))  # 限制范围
            self.last_mouse_pos = pos
            
        elif self.is_rotating:
            # 处理旋转
            if self.text_rect:
                center_x = self.text_rect.x() + self.text_rect.width() // 2
                center_y = self.text_rect.y() + self.text_rect.height() // 2
                
                dx1 = self.last_mouse_pos.x() - center_x
                dy1 = self.last_mouse_pos.y() - center_y
                dx2 = pos.x() - center_x
                dy2 = pos.y() - center_y
                
                angle1 = self._vector_angle(dx1, dy1)
                angle2 = self._vector_angle(dx2, dy2)
                angle_diff = angle2 - angle1
                
                self.rotation_angle = self.original_angle + angle_diff
                self.rotation_angle = self.rotation_angle % 360  # 标准化
                self.last_mouse_pos = pos
        
        elif self.is_moving:
            # 处理移动
            dx = pos.x() - self.last_mouse_pos.x()
            dy = pos.y() - self.last_mouse_pos.y()
            
            self.translation = QPoint(
                self.original_translation.x() + dx,
                self.original_translation.y() + dy
            )
            self.last_mouse_pos = pos
        
        # 更新光标
        self._update_cursor()
        
        # 重绘
        if self.is_dragging:
            self.update()
            # 发送编辑信号
            self.text_edited.emit(self.text, self.font, self.color, 
                                 self.scale_factor, self.rotation_angle)
    
    def mouseReleaseEvent(self, event):
        """鼠标释放事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_scaling = False
            self.is_rotating = False
            self.is_moving = False
            self.is_dragging = False
            
            # 停止自动提交计时器
            self.auto_commit_timer.stop()
            
            # 发送编辑完成的信号
            self.text_edited.emit(self.text, self.font, self.color, 
                                 self.scale_factor, self.rotation_angle)
            
            self.update()
    
    def _vector_angle(self, dx, dy):
        """计算向量角度"""
        angle = math.degrees(math.atan2(dy, dx))
        return angle if angle >= 0 else angle + 360
    
    def _auto_commit(self):
        """自动提交（用于实时预览）"""
        if self.is_dragging:
            self.text_edited.emit(self.text, self.font, self.color, 
                                 self.scale_factor, self.rotation_angle)
    
    def _commit_text(self):
        """提交文字"""
        self.text_committed.emit(self.text, self.font, self.color, 
                                self.scale_factor, self.rotation_angle)
    
    def set_text(self, text):
        """设置文字"""
        self.text = text
        self._update_text_rect()
        self.update()
    
    def set_font(self, font):
        """设置字体"""
        self.font = font
        self._update_text_rect()
        self.update()
    
    def set_color(self, color):
        """设置颜色"""
        self.color = color
        self.update()
    
    def get_text_properties(self):
        """获取文字属性"""
        return self.text, self.font, self.color, self.scale_factor, self.rotation_angle
    
    def start_editing(self):
        """开始编辑"""
        self.is_editing = True
        self.update()
    
    def stop_editing(self):
        """停止编辑"""
        self.is_editing = False
        self.update()


class TextDialog(QDialog):
    """文字属性对话框 - 支持预览和编辑，完整透明色支持"""
    
    text_accepted = pyqtSignal(str, QFont, QColor, float, float)  # 文字、字体、颜色、缩放、旋转
    
    def __init__(self, parent=None, initial_text="", initial_font=None, initial_color=None):
        super().__init__(parent)
        self.setWindowTitle("文字属性")
        self.setFixedSize(600, 500)
        
        self.initial_text = initial_text if initial_text else "请输入文字"
        self.initial_font = initial_font if initial_font else QFont("Arial", 24)
        self.initial_color = initial_color if initial_color else QColor("black")
        
        self._init_ui()
        self._connect_signals()
    
    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        # 文字编辑区域
        edit_layout = QHBoxLayout()
        edit_layout.addWidget(QLabel("文字内容:"))
        self.text_edit = QLineEdit()
        self.text_edit.setText(self.initial_text)
        if not self.initial_text or self.initial_text == "请输入文字":
            self.text_edit.selectAll()
        edit_layout.addWidget(self.text_edit)
        layout.addLayout(edit_layout)
        
        # 字体选择区域
        font_layout = QGridLayout()
        font_layout.setSpacing(5)
        
        # 字体名称
        font_layout.addWidget(QLabel("字体:"), 0, 0)
        self.font_combo = QFontComboBox()
        if self.initial_font:
            self.font_combo.setCurrentFont(self.initial_font)
        else:
            self.font_combo.setCurrentFont(QFont("Arial"))
        font_layout.addWidget(self.font_combo, 0, 1, 1, 2)
        
        # 字号
        font_layout.addWidget(QLabel("字号:"), 1, 0)
        self.size_spin = QSpinBox()
        self.size_spin.setRange(6, 144)
        if self.initial_font:
            self.size_spin.setValue(self.initial_font.pointSize())
        else:
            self.size_spin.setValue(24)
        font_layout.addWidget(self.size_spin, 1, 1)
        
        # 字体样式
        self.bold_check = QCheckBox("粗体")
        self.italic_check = QCheckBox("斜体")
        self.underline_check = QCheckBox("下划线")
        
        if self.initial_font:
            self.bold_check.setChecked(self.initial_font.bold())
            self.italic_check.setChecked(self.initial_font.italic())
            self.underline_check.setChecked(self.initial_font.underline())
        
        font_layout.addWidget(self.bold_check, 1, 2)
        font_layout.addWidget(self.italic_check, 2, 1)
        font_layout.addWidget(self.underline_check, 2, 2)
        
        layout.addLayout(font_layout)
        
        # 颜色选择
        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("颜色:"))
        self.color_button = QPushButton()
        self.color_button.setFixedSize(30, 30)
        self.color = self.initial_color
        self._update_color_button()
        self.color_button.clicked.connect(self._choose_color)
        color_layout.addWidget(self.color_button)
        
        # 透明色按钮
        self.transparent_button = QPushButton("透明")
        self.transparent_button.setFixedSize(60, 30)
        self.transparent_button.clicked.connect(self._choose_transparent)
        self.transparent_button.setStyleSheet("""
            QPushButton {
                background-color: #4d4d4d; color: white;
                border: 1px solid #5d5d5d; border-radius: 4px;
            }
            QPushButton:hover { background-color: #5d5d5d; }
        """)
        color_layout.addWidget(self.transparent_button)
        
        color_layout.addStretch()
        layout.addLayout(color_layout)
        
        # 分隔线
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator)
        
        # 文字编辑预览区域
        preview_label = QLabel("编辑预览(可拖动、缩放、旋转，外部点击提交)")
        preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_label.setStyleSheet("font-weight: bold; color: #333;")
        layout.addWidget(preview_label)
        
        # 创建文字编辑控件
        self.text_editor = TextEditWidget(
            self.initial_text if self.initial_text else "示例文字",
            self.font_combo.currentFont(),
            self.color
        )
        self.text_editor.setMinimumHeight(200)
        layout.addWidget(self.text_editor)
        
        # 变换信息显示
        info_layout = QHBoxLayout()
        self.scale_label = QLabel("缩放: 100%")
        self.rotation_label = QLabel("旋转: 0°")
        info_layout.addWidget(self.scale_label)
        info_layout.addStretch()
        info_layout.addWidget(self.rotation_label)
        layout.addLayout(info_layout)
        
        # 变换控制
        transform_layout = QHBoxLayout()
        
        # 缩放控制
        scale_layout = QHBoxLayout()
        scale_layout.addWidget(QLabel("缩放:"))
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(10, 500)  # 10% 到 500%
        self.scale_slider.setValue(100)
        self.scale_slider.valueChanged.connect(self._on_scale_slider_changed)
        scale_layout.addWidget(self.scale_slider)
        transform_layout.addLayout(scale_layout)
        
        # 旋转控制
        rotate_layout = QHBoxLayout()
        rotate_layout.addWidget(QLabel("旋转:"))
        self.rotate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rotate_slider.setRange(0, 360)
        self.rotate_slider.setValue(0)
        self.rotate_slider.valueChanged.connect(self._on_rotate_slider_changed)
        rotate_layout.addWidget(self.rotate_slider)
        transform_layout.addLayout(rotate_layout)
        
        layout.addLayout(transform_layout)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        
        # 重置按钮
        self.reset_button = QPushButton("重置变换")
        self.reset_button.clicked.connect(self._reset_transform)
        self.reset_button.setStyleSheet("""
            QPushButton {
                background-color: #4d4d4d; color: white;
                border: 1px solid #5d5d5d; padding: 4px;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #5d5d5d; }
        """)
        button_layout.addWidget(self.reset_button)
        
        button_layout.addStretch()
        
        # 确定取消按钮
        self.ok_button = QPushButton("确定")
        self.ok_button.setDefault(True)
        self.ok_button.clicked.connect(self.accept)
        
        self.cancel_button = QPushButton("取消")
        self.cancel_button.clicked.connect(self.reject)
        
        # 设置按钮样式
        button_style = """
            QPushButton {
                background-color: #4d4d4d; color: white;
                border: 1px solid #5d5d5d; padding: 6px 12px;
                border-radius: 4px; min-width: 60px;
            }
            QPushButton:hover { background-color: #5d5d5d; }
        """
        self.ok_button.setStyleSheet(button_style)
        self.cancel_button.setStyleSheet(button_style)
        
        button_layout.addWidget(self.ok_button)
        button_layout.addWidget(self.cancel_button)
        
        layout.addLayout(button_layout)
        
        # 初始化预览
        self._update_preview()
        
        # 开始编辑模式
        self.text_editor.start_editing()
    
    def _connect_signals(self):
        """连接信号"""
        # 文字内容变化
        self.text_edit.textChanged.connect(self._on_text_changed)
        
        # 字体变化
        self.font_combo.currentFontChanged.connect(self._on_font_changed)
        self.size_spin.valueChanged.connect(self._on_size_changed)
        self.bold_check.stateChanged.connect(self._on_style_changed)
        self.italic_check.stateChanged.connect(self._on_style_changed)
        self.underline_check.stateChanged.connect(self._on_style_changed)
        
        # 文字编辑器信号
        self.text_editor.text_edited.connect(self._on_text_edited)
        self.text_editor.text_committed.connect(self._on_text_committed)
    
    def _choose_color(self):
        """选择颜色"""
        color_dialog = QColorDialog(self)
        color_dialog.setOption(QColorDialog.ColorDialogOption.ShowAlphaChannel)
        color_dialog.setCurrentColor(self.color)
        
        if color_dialog.exec():
            color = color_dialog.selectedColor()
            self.color = color
            self._update_color_button()
            self.text_editor.set_color(color)
            self._update_info_labels()
    
    def _choose_transparent(self):
        """选择透明色"""
        transparent_color = QColor(0, 0, 0, 0)
        self.color = transparent_color
        self._update_color_button()
        self.text_editor.set_color(transparent_color)
        self._update_info_labels()
    
    def _update_color_button(self):
        """更新颜色按钮显示"""
        # 创建棋盘格图案
        pixmap = QPixmap(30, 30)
        pixmap.fill(QColor(200, 200, 200))
        
        painter = QPainter(pixmap)
        painter.fillRect(0, 0, 15, 15, QColor(150, 150, 150))
        painter.fillRect(15, 15, 15, 15, QColor(150, 150, 150))
        
        # 绘制颜色（如果有alpha）
        if self.color.isValid() and self.color.alpha() > 0:
            painter.setOpacity(self.color.alpha() / 255.0)
            painter.fillRect(pixmap.rect(), self.color)
        
        painter.end()
        
        self.color_button.setIcon(QIcon(pixmap))
        self.color_button.setStyleSheet("border: 1px solid #5d5d5d; border-radius: 4px;")
    
    def _on_text_changed(self, text):
        """文字内容变化"""
        self.text_editor.set_text(text)
        self._update_info_labels()
    
    def _on_font_changed(self, font):
        """字体变化"""
        font.setPointSize(self.size_spin.value())
        font.setBold(self.bold_check.isChecked())
        font.setItalic(self.italic_check.isChecked())
        font.setUnderline(self.underline_check.isChecked())
        
        self.text_editor.set_font(font)
        self._update_info_labels()
    
    def _on_size_changed(self, size):
        """字号变化"""
        font = self.font_combo.currentFont()
        font.setPointSize(size)
        font.setBold(self.bold_check.isChecked())
        font.setItalic(self.italic_check.isChecked())
        font.setUnderline(self.underline_check.isChecked())
        
        self.text_editor.set_font(font)
        self._update_info_labels()
    
    def _on_style_changed(self):
        """字体样式变化"""
        font = self.font_combo.currentFont()
        font.setPointSize(self.size_spin.value())
        font.setBold(self.bold_check.isChecked())
        font.setItalic(self.italic_check.isChecked())
        font.setUnderline(self.underline_check.isChecked())
        
        self.text_editor.set_font(font)
        self._update_info_labels()
    
    def _on_text_edited(self, text, font, color, scale, rotation):
        """文字编辑完成"""
        # 更新滑块
        self.scale_slider.blockSignals(True)
        self.scale_slider.setValue(int(scale * 100))
        self.scale_slider.blockSignals(False)
        
        self.rotate_slider.blockSignals(True)
        self.rotate_slider.setValue(int(rotation))
        self.rotate_slider.blockSignals(False)
        
        self._update_info_labels()
    
    def _on_text_committed(self, text, font, color, scale, rotation):
        """文字提交"""
        # 如果文字被提交，关闭对话框
        self.accept()
    
    def _update_preview(self):
        """更新预览"""
        self._update_info_labels()
    
    def _update_info_labels(self):
        """更新信息标签"""
        scale_percent = int(self.text_editor.scale_factor * 100)
        rotation_deg = int(self.text_editor.rotation_angle)
        
        self.scale_label.setText(f"缩放: {scale_percent}%")
        self.rotation_label.setText(f"旋转: {rotation_deg}°")
    
    def _on_scale_slider_changed(self, value):
        """缩放滑块变化"""
        self.text_editor.scale_factor = value / 100.0
        self.text_editor.update()
        self._update_info_labels()
    
    def _on_rotate_slider_changed(self, value):
        """旋转滑块变化"""
        self.text_editor.rotation_angle = value
        self.text_editor.update()
        self._update_info_labels()
    
    def _reset_transform(self):
        """重置变换"""
        self.text_editor.scale_factor = 1.0
        self.text_editor.rotation_angle = 0.0
        self.text_editor.translation = QPoint(0, 0)
        self.text_editor.update()
        
        # 重置滑块
        self.scale_slider.setValue(100)
        self.rotate_slider.setValue(0)
        
        self._update_info_labels()
    
    def accept(self):
        """接受对话框"""
        text = self.text_edit.text()
        if text and text != "请输入文字":
            # 获取当前字体
            font = self.font_combo.currentFont()
            font.setPointSize(self.size_spin.value())
            font.setBold(self.bold_check.isChecked())
            font.setItalic(self.italic_check.isChecked())
            font.setUnderline(self.underline_check.isChecked())
            
            # 获取变换参数
            scale_factor = self.text_editor.scale_factor
            rotation_angle = self.text_editor.rotation_angle
            
            # 停止编辑模式
            self.text_editor.stop_editing()
            
            # 发出信号
            self.text_accepted.emit(text, font, self.color, scale_factor, rotation_angle)
            super().accept()
        else:
            QApplication.beep()  # 提示音
    
    def reject(self):
        """取消对话框"""
        # 停止编辑模式
        self.text_editor.stop_editing()
        super().reject()
    
    def get_text_properties(self):
        """获取文字属性"""
        font = self.font_combo.currentFont()
        font.setPointSize(self.size_spin.value())
        font.setBold(self.bold_check.isChecked())
        font.setItalic(self.italic_check.isChecked())
        font.setUnderline(self.underline_check.isChecked())
        
        return (
            self.text_edit.text(),
            font,
            self.color,
            self.text_editor.scale_factor,
            self.text_editor.rotation_angle
        )
    
    def get_text(self):
        """获取文字内容"""
        return self.text_edit.text()
    
    def get_font(self):
        """获取字体"""
        font = self.font_combo.currentFont()
        font.setPointSize(self.size_spin.value())
        font.setBold(self.bold_check.isChecked())
        font.setItalic(self.italic_check.isChecked())
        font.setUnderline(self.underline_check.isChecked())
        return font
    
    def get_color(self):
        """获取颜色"""
        return self.color
    
    def mousePressEvent(self, event):
        """鼠标按下事件 - 处理外部点击"""
        # 检查是否点击在对话框外部区域
        if not self.text_editor.geometry().contains(event.pos()):
            # 提交文字并关闭
            self.accept()
        else:
            super().mousePressEvent(event)