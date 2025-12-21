# tool_system.py - 优化选区工具，改进用户体验（完整版）
from PyQt6.QtCore import Qt, QPointF, QRect, QPoint, QTimer, QRectF, QLineF
from PyQt6.QtGui import (QColor, QPen, QPainter, QImage, QBrush, QPixmap, 
                         QPolygon, QPainterPath, QFont, QFontMetrics, QTransform,
                         QCursor)
from PyQt6.QtWidgets import QPushButton, QDialog, QApplication, QMenu
import math
import random
from functools import lru_cache
import time

class ToolManager:
    """工具管理器"""
    def __init__(self, controller):
        self.controller = controller
        self.active_tool = None
        self.tools = {}
        
        # 注册工具
        self._register_tools()
    
    def _register_tools(self):
        """注册所有工具"""
        tool_classes = {
            'brush': BrushTool,
            'airbrush': AirbrushTool,
            'eraser': EraserTool,
            'fill': FillTool,
            'line': LineTool,
            'curve': CurveTool,
            'rectangle': RectangleTool,
            'ellipse': EllipseTool,
            'star': StarTool,
            'polygon': PolygonTool,
            'rounded_rect': RoundedRectTool,
            'picker': PickerTool,
            'text': TextTool,
            'rect_select': RectSelectTool,
            'ellipse_select': EllipseSelectTool,
            'polygon_select': PolygonSelectTool,
        }
        
        for tool_id, tool_class in tool_classes.items():
            self.tools[tool_id] = tool_class(self.controller)
    
    def set_active_tool(self, tool_id):
        """设置激活的工具"""
        self.active_tool = tool_id
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit(f"激活工具: {tool_id}")
    
    def get_tool(self, tool_id):
        """获取指定工具"""
        return self.tools.get(tool_id)


class BaseTool:
    """基础工具类"""
    def __init__(self, controller):
        self.controller = controller
        self.start_pos = None
        self.end_pos = None
        self.drawing = False
        self.last_point = None
        self.draw_batch_started = False
        
        # 工具状态
        self.tool_state = {
            'mouse_button': None,
            'is_ctrl_pressed': False,
            'is_shift_pressed': False,
            'is_right_button_during_drag': False,
        }
    
    def mouse_press(self, event, image_pos):
        """鼠标按下事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.tool_state['mouse_button'] = 'left'
            self.tool_state['is_right_button_during_drag'] = False
        elif event.button() == Qt.MouseButton.RightButton:
            self.tool_state['mouse_button'] = 'right'
            self.tool_state['is_right_button_during_drag'] = True
        
        self.tool_state['is_ctrl_pressed'] = (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        self.tool_state['is_shift_pressed'] = (event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.draw_batch_started = False
    
    def mouse_move(self, event, image_pos):
        """鼠标移动事件"""
        if event.buttons() & Qt.MouseButton.RightButton:
            self.tool_state['is_right_button_during_drag'] = True
            self.tool_state['mouse_button'] = 'right'
        elif event.buttons() & Qt.MouseButton.LeftButton:
            self.tool_state['is_right_button_during_drag'] = False
            self.tool_state['mouse_button'] = 'left'
        
        self.tool_state['is_ctrl_pressed'] = (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        self.tool_state['is_shift_pressed'] = (event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
    
    def mouse_release(self, event, image_pos):
        """鼠标释放事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.tool_state['mouse_button'] = 'left'
        elif event.button() == Qt.MouseButton.RightButton:
            self.tool_state['mouse_button'] = 'right'
        self.tool_state['is_right_button_during_drag'] = False
    
    def key_press(self, event):
        """键盘按下事件"""
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()
            return True
        return False
    
    def cancel(self):
        """取消当前操作"""
        self.drawing = False
        self.reset_states()
        
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("操作已取消")
    
    def reset_states(self):
        """重置工具状态"""
        self.tool_state = {
            'mouse_button': None,
            'is_ctrl_pressed': False,
            'is_shift_pressed': False,
            'is_right_button_during_drag': False,
        }
        self.draw_batch_started = False
    
    def _get_drawing_color(self):
        """获取绘制颜色"""
        if self.tool_state['is_right_button_during_drag']:
            return self.controller.get_current_bg_color()
        else:
            button = self.tool_state['mouse_button']
            if button == 'right':
                return self.controller.get_current_bg_color()
            return self.controller.get_current_fg_color()
    
    def _apply_constraint(self, start_x, start_y, end_x, end_y, constraint_type='square'):
        """应用约束(正方形、圆形等)"""
        if not self.tool_state['is_shift_pressed']:
            return end_x, end_y
        
        dx = end_x - start_x
        dy = end_y - start_y
        
        if constraint_type in ['square', 'circle']:
            max_dist = max(abs(dx), abs(dy))
            new_end_x = start_x + (max_dist if dx >= 0 else -max_dist)
            new_end_y = start_y + (max_dist if dy >= 0 else -max_dist)
            return new_end_x, new_end_y
        elif constraint_type == 'line':
            angle_rad = math.atan2(dy, dx)
            angle_deg = math.degrees(angle_rad)
            constrained_angle_deg = round(angle_deg / 45.0) * 45.0
            constrained_angle_rad = math.radians(constrained_angle_deg)
            dist = math.sqrt(dx**2 + dy**2)
            new_end_x = start_x + dist * math.cos(constrained_angle_rad)
            new_end_y = start_y + dist * math.sin(constrained_angle_rad)
            return new_end_x, new_end_y
        
        return end_x, end_y


# ===================== 从补丁中移植的BaseSelectTool =====================
class BaseSelectTool(BaseTool):
    """选区工具基类 - 解决旋转缩放手柄偏移的核心"""
    def __init__(self, controller):
        super().__init__(controller)
        self.path = QPainterPath()      # 原始形状路径
        self.transform = QTransform()    # 变换矩阵
        self.rotation = 0.0
        self.scale = 1.0
        self.center = QPointF()
        self.active_handle = None
        self.last_pos = QPointF()
        self.is_active = False
        
        # 从原代码继承的选区相关属性
        self.selection_rect = None
        self.selected_content = None
        self.is_moving = False
        self.is_scaling = False
        self.is_rotating = False
        self.scale_handle_rect = None
        self.rotate_handle_rect = None
        self.last_mouse_pos = None
        self.original_rect = None
        self.original_scale = 1.0
        self.original_angle = 0.0
        self.scale_factor = 1.0
        self.rotation_angle = 0.0
        self.transform_matrix = QTransform()
        self.inverse_transform = QTransform()
        self.scale_handle_world = None
        self.rotate_handle_world = None
        self.hover_scale = False
        self.hover_rotate = False
        self.hover_selection = False
        self.handle_size = 20
        self.hotspot_radius = 30

    def _get_inverted_mouse(self, mouse_pos):
        """核心修复：将鼠标位置转回未旋转的空间"""
        inv, ok = self.transform.inverted()
        return inv.map(mouse_pos) if ok else mouse_pos

    def _update_matrix(self):
        """构建变换矩阵"""
        self.transform = QTransform()
        self.transform.translate(self.center.x(), self.center.y())
        self.transform.rotate(self.rotation)
        self.transform.scale(self.scale, self.scale)
        # 将路径中心对齐到变换中心
        local_rect = self.path.boundingRect()
        self.transform.translate(-local_rect.center().x(), -local_rect.center().y())

    def draw(self, painter):
        """绘制选区 - 从补丁中移植"""
        if not self.is_active: return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 应用变换并绘制路径
        painter.setWorldTransform(self.transform, True)
        pen = QPen(QColor(0, 120, 215), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawPath(self.path)
        
        # 绘制手柄
        rect = self.path.boundingRect()
        h_size = 8 / self.scale
        painter.setBrush(QColor(255, 255, 255))
        painter.setPen(QPen(QColor(0, 120, 215), 1))
        for p in [rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()]:
            painter.drawRect(QRectF(p.x()-h_size/2, p.y()-h_size/2, h_size, h_size))
        
        painter.restore()

    # 从原代码继承的选区操作方法
    def _capture_selection(self):
        """捕获选区内容"""
        if not self.selection_rect or not self.controller or not self.controller.layers:
            return
        
        if self.controller.active_layer_index < 0:
            return
        
        active_layer = self.controller.layers[self.controller.active_layer_index]
        layer_image = active_layer['image']
        
        # 提取选区内容
        self.selected_content = layer_image.copy(self.selection_rect)
    
    def _update_transform_matrix(self):
        """更新变换矩阵"""
        if not self.selection_rect:
            return
        
        # 计算中心点（局部坐标）
        center_x = self.selection_rect.x() + self.selection_rect.width() // 2
        center_y = self.selection_rect.y() + self.selection_rect.height() // 2
        
        # 构建变换矩阵：平移->旋转->缩放->反向平移
        self.transform_matrix = QTransform()
        self.transform_matrix.translate(center_x, center_y)
        self.transform_matrix.rotate(self.rotation_angle)
        self.transform_matrix.scale(self.scale_factor, self.scale_factor)
        self.transform_matrix.translate(-center_x, -center_y)
        
        # 计算逆矩阵
        if self.transform_matrix.isInvertible():
            self.inverse_transform = self.transform_matrix.inverted()[0]
        else:
            self.inverse_transform = QTransform()
    
    def _update_handle_rects(self):
        """更新控制点矩形 - 修复坐标转换"""
        if not self.selection_rect:
            return
        
        # **关键修复：先更新变换矩阵**
        self._update_transform_matrix()
        
        # 缩放手柄（右下角）的局部坐标
        local_scale_point = QPointF(
            self.selection_rect.x() + self.selection_rect.width(),
            self.selection_rect.y() + self.selection_rect.height()
        )
        
        # 旋转手柄（右上角）的局部坐标
        local_rotate_point = QPointF(
            self.selection_rect.x() + self.selection_rect.width(),
            self.selection_rect.y()
        )
        
        # **关键修复：应用变换得到世界坐标**
        self.scale_handle_world = self.transform_matrix.map(local_scale_point)
        self.rotate_handle_world = self.transform_matrix.map(local_rotate_point)
        
        # 计算显示用的矩形（用于绘制）
        if self.scale_handle_world:
            self.scale_handle_rect = QRect(
                int(self.scale_handle_world.x() - self.handle_size // 2),
                int(self.scale_handle_world.y() - self.handle_size // 2),
                self.handle_size, self.handle_size
            )
        
        if self.rotate_handle_world:
            self.rotate_handle_rect = QRect(
                int(self.rotate_handle_world.x() - self.handle_size // 2),
                int(self.rotate_handle_world.y() - self.handle_size // 2),
                self.handle_size, self.handle_size
            )
    
    def _is_near_point(self, point, target, radius):
        """检查点是否在目标点附近"""
        dx = point.x() - target.x()
        dy = point.y() - target.y()
        distance = math.sqrt(dx * dx + dy * dy)
        return distance <= radius
    
    def _update_preview(self):
        """更新选区预览"""
        if not self.controller or not self.controller.current_image:
            return
        
        if not self.start_pos or not self.end_pos:
            return
        
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
        
        canvas_size = self.controller.current_image.size()
        if canvas_size.width() <= 0 or canvas_size.height() <= 0:
            return
        
        temp_image = QImage(canvas_size, QImage.Format.Format_ARGB32_Premultiplied)
        if temp_image.isNull():
            return
            
        temp_image.fill(QColor(0, 0, 0, 0))
        
        painter = QPainter()
        if not painter.begin(temp_image):
            return
        
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            pen = QPen(QColor(0, 150, 255), 2, Qt.PenStyle.DashLine)
            pen.setDashPattern([4, 4])
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            
            x1 = int(min(self.start_pos.x(), self.end_pos.x()))
            y1 = int(min(self.start_pos.y(), self.end_pos.y()))
            x2 = int(max(self.start_pos.x(), self.end_pos.x()))
            y2 = int(max(self.start_pos.y(), self.end_pos.y()))
            
            self._draw_selection_shape(painter, x1, y1, x2 - x1, y2 - y1)
        finally:
            painter.end()
        
        self.controller.temp_pixmap = QPixmap.fromImage(temp_image)
        
        if self.controller.canvas:
            self.controller.canvas.update()
    
    def _draw_selection_shape(self, painter, x, y, w, h):
        """绘制选区形状 - 子类重写"""
        painter.drawRect(x, y, w, h)
    
    def _update_selection_preview(self):
        """更新选区预览 - 改进视觉反馈"""
        if not self.controller or not self.controller.current_image:
            return
        
        if not self.selection_rect:
            return
        
        canvas_size = self.controller.current_image.size()
        temp_image = QImage(canvas_size, QImage.Format.Format_ARGB32_Premultiplied)
        if temp_image.isNull():
            return
            
        temp_image.fill(QColor(0, 0, 0, 0))
        
        painter = QPainter()
        if not painter.begin(temp_image):
            return
        
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            # 应用变换矩阵
            self._update_transform_matrix()
            painter.setTransform(self.transform_matrix)
            
            # 绘制选区内容
            if self.selected_content and not self.selected_content.isNull():
                scaled_content = self.selected_content.scaled(
                    self.selection_rect.size(),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                painter.drawImage(self.selection_rect.topLeft(), scaled_content)
            
            # 重置变换以绘制手柄（手柄在世界坐标中）
            painter.setTransform(QTransform())
            
            # 更新手柄位置
            self._update_handle_rects()
            
            # 绘制选区边框（变换后）
            border_color = QColor(0, 200, 255) if self.hover_selection else QColor(0, 150, 255)
            pen = QPen(border_color, 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            
            painter.setTransform(self.transform_matrix)
            self._draw_selection_shape(painter, 
                self.selection_rect.x(), 
                self.selection_rect.y(),
                self.selection_rect.width(),
                self.selection_rect.height()
            )
            
            # 重置变换绘制手柄
            painter.setTransform(QTransform())
            
            # **改进：绘制更明显的控制点**
            # 缩放手柄（红色）
            if self.scale_handle_rect:
                scale_color = QColor(255, 120, 120) if self.hover_scale else QColor(255, 50, 50)
                painter.setBrush(QBrush(scale_color))
                painter.setPen(QPen(QColor(255, 255, 255), 2))
                painter.drawRect(self.scale_handle_rect)
                # 绘制对角线指示
                painter.drawLine(self.scale_handle_rect.topLeft(), 
                               self.scale_handle_rect.bottomRight())
                painter.drawLine(self.scale_handle_rect.topRight(), 
                               self.scale_handle_rect.bottomLeft())
            
            # 旋转手柄（绿色圆形）
            if self.rotate_handle_rect:
                rotate_color = QColor(120, 255, 120) if self.hover_rotate else QColor(50, 255, 50)
                painter.setBrush(QBrush(rotate_color))
                painter.setPen(QPen(QColor(255, 255, 255), 2))
                painter.drawEllipse(self.rotate_handle_rect)
                # 绘制旋转箭头
                center = self.rotate_handle_rect.center()
                radius = self.handle_size // 2 - 2
                painter.drawArc(center.x() - radius, center.y() - radius, 
                              radius * 2, radius * 2, 30 * 16, 300 * 16)
            
            # 绘制中心点（黄色）
            if self.transform_matrix:
                center_world = self.transform_matrix.map(
                    QPointF(self.selection_rect.x() + self.selection_rect.width() // 2,
                           self.selection_rect.y() + self.selection_rect.height() // 2)
                )
                painter.setBrush(QBrush(QColor(255, 255, 0)))
                painter.setPen(QPen(QColor(0, 0, 0), 2))
                painter.drawEllipse(int(center_world.x()) - 5, int(center_world.y()) - 5, 10, 10)
            
        finally:
            painter.end()
        
        self.controller.temp_pixmap = QPixmap.fromImage(temp_image)
        
        if self.controller.canvas:
            self.controller.canvas.update()
    
    def _finalize_selection(self):
        """完成选区创建"""
        if not self.start_pos or not self.end_pos:
            return
        
        x1 = int(min(self.start_pos.x(), self.end_pos.x()))
        y1 = int(min(self.start_pos.y(), self.end_pos.y()))
        x2 = int(max(self.start_pos.x(), self.end_pos.x()))
        y2 = int(max(self.start_pos.y(), self.end_pos.y()))
        
        self.selection_rect = QRect(x1, y1, x2 - x1, y2 - y1)
        
        if self.selection_rect.width() > 1 and self.selection_rect.height() > 1:
            self.is_active = True
            self._capture_selection()
            self._update_selection_preview()
            
            if self.controller and hasattr(self.controller, 'status_updated'):
                self.controller.status_updated.emit(
                    f"选区创建: {self.selection_rect.width()}x{self.selection_rect.height()} | 拖动移动,右下角缩放,右上角旋转"
                )
        else:
            self.cancel()
    
    def _commit_selection(self):
        """提交选区变换"""
        if not self.is_active or not self.selection_rect:
            return False
        
        if not self.selected_content or self.selected_content.isNull():
            return False
        
        def apply_selection_transform(painter):
            """应用选区变换到图层"""
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            # 保存原始状态
            painter.save()
            
            # 应用变换
            center_x = self.selection_rect.x() + self.selection_rect.width() // 2
            center_y = self.selection_rect.y() + self.selection_rect.height() // 2
            
            painter.translate(center_x, center_y)
            painter.rotate(self.rotation_angle)
            painter.scale(self.scale_factor, self.scale_factor)
            painter.translate(-center_x, -center_y)
            
            # 绘制变换后的选区内容
            scaled_content = self.selected_content.scaled(
                self.selection_rect.size(),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            painter.drawImage(self.selection_rect.topLeft(), scaled_content)
            
            # 恢复原始状态
            painter.restore()
        
        save_history = True
        self.controller.draw_on_active_layer(apply_selection_transform, save_history)
        
        # 重置选区状态
        self.is_active = False
        self.selection_rect = None
        self.selected_content = None
        self.scale_factor = 1.0
        self.rotation_angle = 0.0
        
        # 清除预览
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("选区变换已应用")
        
        return True
    
    def copy_selection(self):
        """复制选区"""
        if not self.is_active or not self.selected_content:
            return False
        
        clipboard = QApplication.clipboard()
        clipboard.setImage(self.selected_content)
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("已复制选区内容")
        return True
    
    def cut_selection(self):
        """剪切选区"""
        if not self.is_active or not self.selection_rect:
            return False
        
        # 复制到剪贴板
        self.copy_selection()
        
        # 删除选区内容
        self.delete_selection()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("已剪切选区内容")
        return True
    
    def paste_selection(self):
        """粘贴选区"""
        clipboard = QApplication.clipboard()
        image = clipboard.image()
        
        if image.isNull():
            if self.controller and hasattr(self.controller, 'status_updated'):
                self.controller.status_updated.emit("剪贴板无图像内容")
            return False
        
        # 创建新选区
        self.selection_rect = QRect(10, 10, image.width(), image.height())
        self.selected_content = image
        self.is_active = True
        self.scale_factor = 1.0
        self.rotation_angle = 0.0
        
        self._update_selection_preview()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("已粘贴图像")
        return True
    
    def delete_selection(self):
        """删除选区内容"""
        if not self.is_active or not self.selection_rect:
            return False
        
        def clear_selection(painter):
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(self.selection_rect, QColor(0, 0, 0, 0))
        
        self.controller.draw_on_active_layer(clear_selection, True)
        
        self.cancel()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("已删除选区内容")
        return True
    
    def cancel(self):
        """取消选区"""
        super().cancel()
        self.is_active = False
        self.selection_rect = None
        self.selected_content = None
        self.scale_factor = 1.0
        self.rotation_angle = 0.0
        self.scale_handle_rect = None
        self.rotate_handle_rect = None
        self.scale_handle_world = None
        self.rotate_handle_world = None
        self.transform_matrix = QTransform()
        self.inverse_transform = QTransform()
        
        # 重置悬停状态
        self.hover_scale = False
        self.hover_rotate = False
        self.hover_selection = False
        
        # 恢复默认光标
        if self.controller and self.controller.canvas:
            self.controller.canvas.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()


# ===================== 从补丁中移植的RectSelectTool =====================
class RectSelectTool(BaseSelectTool):
    """矩形选区工具 - 从补丁中移植修复版本"""
    def mouse_press(self, event, pos):
        # 从补丁中移植的鼠标按下处理
        if not self.is_active:
            self.is_active = True
            self.center = pos
            self.path = QPainterPath()
            self.path.addRect(-1, -1, 2, 2) # 初始微小矩形
            self.active_handle = 'se' 
        else:
            local_pos = self._get_inverted_mouse(pos)
            # 简单的碰撞检测
            if self.path.boundingRect().contains(local_pos):
                self.active_handle = 'move'
            else:
                self.is_active = False # 点击外部取消
        self.last_pos = pos
        self._update_matrix()
        self._update_selection_preview()

    def mouse_move(self, event, pos):
        # 从补丁中移植的鼠标移动处理
        if not self.active_handle: 
            return
            
        if self.active_handle == 'move':
            self.center += (pos - self.last_pos)
        elif self.active_handle == 'se':
            local_pos = self._get_inverted_mouse(pos)
            rect = self.path.boundingRect()
            new_rect = QRectF(rect.topLeft(), local_pos)
            self.path = QPainterPath()
            self.path.addRect(new_rect)
        self._update_matrix()
        self.last_pos = pos
        
        if self.controller and self.controller.canvas:
            self.controller.canvas.update()


class EllipseSelectTool(BaseSelectTool):
    """椭圆选区工具"""
    
    def _draw_selection_shape(self, painter, x, y, w, h):
        """绘制椭圆选区形状"""
        painter.drawEllipse(x, y, w, h)
    
    def _capture_selection(self):
        """捕获椭圆选区内容"""
        if not self.selection_rect or not self.controller or not self.controller.layers:
            return
        
        if self.controller.active_layer_index < 0:
            return
        
        active_layer = self.controller.layers[self.controller.active_layer_index]
        layer_image = active_layer['image']
        
        # 创建圆形/椭圆形蒙版
        mask = QImage(self.selection_rect.size(), QImage.Format.Format_ARGB32)
        mask.fill(Qt.GlobalColor.transparent)
        
        mask_painter = QPainter(mask)
        mask_painter.setBrush(Qt.GlobalColor.white)
        mask_painter.setPen(Qt.PenStyle.NoPen)
        mask_painter.drawEllipse(0, 0, self.selection_rect.width(), self.selection_rect.height())
        mask_painter.end()
        
        # 提取选区内容并应用蒙版
        self.selected_content = layer_image.copy(self.selection_rect)
        self.selected_content.setAlphaChannel(mask)
    
    def delete_selection(self):
        """删除椭圆选区内容"""
        if not self.is_active or not self.selection_rect:
            return False
        
        def clear_ellipse_selection(painter):
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.setBrush(QBrush(QColor(0, 0, 0, 0)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(self.selection_rect)
        
        self.controller.draw_on_active_layer(clear_ellipse_selection, True)
        
        self.cancel()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("已删除椭圆选区内容")
        return True


# ===================== 从补丁中移植的PolygonSelectTool =====================
class PolygonSelectTool(BaseSelectTool):
    """多边形选区工具 - 从补丁中移植的简化修复版本"""
    def __init__(self, controller):
        super().__init__(controller)
        self.points = []
        self.drawing_mode = True

    def mouse_press(self, event, image_pos):
        """鼠标按下事件 - 从补丁中移植"""
        if self.drawing_mode:
            if len(self.points) > 2 and QLineF(image_pos, self.points[0]).length() < 15:
                self._finish_polygon()
            else:
                self.points.append(image_pos)
        else:
            # 如果不在绘制模式，让基类处理变换操作
            self.active_handle = 'move' if self.get_world_path().contains(image_pos) else None
        self.controller.canvas.update()

    def _finish_polygon(self):
        """从补丁中移植：完成多边形"""
        self.drawing_mode = False
        self.is_active = True
        self.path = QPainterPath()
        self.path.addPolygon(self.points)
        self.path.closeSubpath()
        self.center = self.path.boundingRect().center()
        self._update_matrix()

    def get_world_path(self):
        """从补丁中移植：获取世界坐标下的路径"""
        return self.transform.map(self.path)
    
    def mouse_move(self, event, image_pos):
        """鼠标移动事件"""
        if self.drawing_mode:
            self._update_polygon_preview()
        else:
            # 如果不在绘制模式，让基类处理
            super().mouse_move(event, image_pos)
    
    def _update_polygon_preview(self):
        """更新多边形绘制预览"""
        if not self.controller or not self.controller.current_image:
            return
        
        if len(self.points) == 0:
            return
        
        canvas_size = self.controller.current_image.size()
        temp_image = QImage(canvas_size, QImage.Format.Format_ARGB32_Premultiplied)
        if temp_image.isNull():
            return
            
        temp_image.fill(QColor(0, 0, 0, 0))
        
        painter = QPainter()
        if not painter.begin(temp_image):
            return
        
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            # 绘制多边形边
            if len(self.points) > 1:
                pen = QPen(QColor(0, 150, 255), 2)
                painter.setPen(pen)
                
                for i in range(len(self.points) - 1):
                    painter.drawLine(self.points[i], self.points[i + 1])
                
                # 绘制从最后一个点到第一个点的线（如果有多于2个点）
                if len(self.points) >= 3:
                    painter.drawLine(self.points[-1], self.points[0])
            
            # 绘制控制点
            painter.setBrush(QBrush(QColor(0, 150, 255)))
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            
            for point in self.points:
                painter.drawEllipse(point, 5, 5)
            
            # 提示文字
            if len(self.points) >= 3:
                painter.setPen(QPen(QColor(255, 255, 255), 1))
                painter.setFont(QFont("Arial", 10))
                tip_text = "点击第一个点闭合多边形 | 按ESC取消"
                painter.drawText(10, 20, tip_text)
        
        finally:
            painter.end()
        
        self.controller.temp_pixmap = QPixmap.fromImage(temp_image)
        
        if self.controller.canvas:
            self.controller.canvas.update()
    
    def key_press(self, event):
        """处理按键事件"""
        if self.drawing_mode:
            if event.key() == Qt.Key.Key_Escape:
                # 取消绘制
                self.points = []
                self.drawing_mode = True
                self.is_active = False
                
                if hasattr(self.controller, 'temp_pixmap'):
                    self.controller.temp_pixmap = None
                    if self.controller.canvas:
                        self.controller.canvas.update()
                
                if self.controller and hasattr(self.controller, 'status_updated'):
                    self.controller.status_updated.emit("多边形绘制已取消")
                return True
            elif event.key() == Qt.Key.Key_Enter or event.key() == Qt.Key.Key_Return:
                # 完成绘制
                if len(self.points) >= 3:
                    self._finish_polygon()
                return True
        else:
            # 不在绘制模式时，让基类处理
            return super().key_press(event)
        
        return False
    
    def cancel(self):
        """取消多边形选区"""
        if self.drawing_mode:
            self.points = []
            self.drawing_mode = True
        else:
            super().cancel()


# ===================== 绘图工具 =====================
class DrawingTool(BaseTool):
    """绘制工具基类"""
    def _draw_on_canvas(self, x, y, is_line=False, start_point=None, end_point=None):
        """在画布上绘制"""
        def do_draw(painter):
            size = self.controller.get_current_size()
            color = self._get_drawing_color()
            opacity = self.controller.get_current_opacity() / 100.0
            
            pen = QPen(color, size)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            
            painter.setPen(pen)
            painter.setOpacity(opacity)
            
            if is_line and start_point and end_point:
                painter.drawLine(int(start_point.x()), int(start_point.y()), 
                               int(end_point.x()), int(end_point.y()))
            else:
                painter.drawPoint(int(x), int(y))
        
        save_history = True
        self.controller.draw_on_active_layer(do_draw, save_history)


class BrushTool(DrawingTool):
    """画笔工具"""
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.drawing = True
            self.last_point = QPointF(image_pos.x(), image_pos.y())
            
            self._draw_on_canvas(image_pos.x(), image_pos.y())
    
    def mouse_move(self, event, image_pos):
        super().mouse_move(event, image_pos)
        if self.drawing and (event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)):
            current_point = QPointF(image_pos.x(), image_pos.y())
            if self.last_point:
                self._draw_on_canvas(0, 0, True, self.last_point, current_point)
            self.last_point = current_point
    
    def mouse_release(self, event, image_pos):
        super().mouse_release(event, image_pos)
        if self.drawing:
            self.drawing = False
            self.last_point = None
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
            self.reset_states()


class EraserTool(DrawingTool):
    """橡皮擦工具"""
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.drawing = True
            self.last_point = QPointF(image_pos.x(), image_pos.y())
            
            self._draw_on_canvas(image_pos.x(), image_pos.y())
    
    def mouse_move(self, event, image_pos):
        super().mouse_move(event, image_pos)
        if self.drawing and (event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)):
            current_point = QPointF(image_pos.x(), image_pos.y())
            if self.last_point:
                self._draw_on_canvas(0, 0, True, self.last_point, current_point)
            self.last_point = current_point
    
    def mouse_release(self, event, image_pos):
        super().mouse_release(event, image_pos)
        if self.drawing:
            self.drawing = False
            self.last_point = None
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
            self.reset_states()
    
    def _draw_on_canvas(self, x, y, is_line=False, start_point=None, end_point=None):
        """橡皮擦绘制（透明擦除）"""
        def do_draw(painter):
            size = self.controller.get_current_size()
            opacity = self.controller.get_current_opacity() / 100.0
            
            # 右键：颜色替换擦除
            if self.tool_state['mouse_button'] == 'right' or self.tool_state['is_right_button_during_drag']:
                target_color = self.controller.get_current_fg_color()
                replace_color = self.controller.get_current_bg_color()
                
                if is_line and start_point and end_point:
                    self._replace_color_along_line(painter, start_point, end_point, size, target_color, replace_color)
                else:
                    self._replace_color_at_point(painter, x, y, size, target_color, replace_color)
            else:
                # 左键：透明擦除
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                pen = QPen(QColor(0, 0, 0, 0), size)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setOpacity(opacity)
                
                if is_line and start_point and end_point:
                    painter.drawLine(int(start_point.x()), int(start_point.y()), 
                                   int(end_point.x()), int(end_point.y()))
                else:
                    painter.drawPoint(int(x), int(y))
        
        save_history = True
        self.controller.draw_on_active_layer(do_draw, save_history)
    
    def _replace_color_at_point(self, painter, x, y, size, target_color, replace_color):
        """在单点替换颜色"""
        radius = size // 2
        draw_device = painter.device()
        if not isinstance(draw_device, QImage):
            return
        
        image = draw_device
        for px in range(max(0, int(x - radius)), min(image.width(), int(x + radius) + 1)):
            for py in range(max(0, int(y - radius)), min(image.height(), int(y + radius) + 1)):
                distance = math.sqrt((px - x)**2 + (py - y)**2)
                if distance <= radius:
                    color = QColor(image.pixel(px, py))
                    if self._is_color_close(color, target_color):
                        painter.setPen(QPen(replace_color, 1))
                        painter.drawPoint(px, py)
    
    def _replace_color_along_line(self, painter, start_point, end_point, size, target_color, replace_color):
        """沿直线替换颜色"""
        dx = end_point.x() - start_point.x()
        dy = end_point.y() - start_point.y()
        length = math.sqrt(dx*dx + dy*dy)
        if length == 0:
            return
        
        steps = max(2, int(length))
        radius = size // 2
        draw_device = painter.device()
        
        if not isinstance(draw_device, QImage):
            return
        
        image = draw_device
        for i in range(steps + 1):
            t = i / steps
            x = start_point.x() + dx * t
            y = start_point.y() + dy * t
            
            for px in range(max(0, int(x - radius)), min(image.width(), int(x + radius) + 1)):
                for py in range(max(0, int(y - radius)), min(image.height(), int(y + radius) + 1)):
                    distance = math.sqrt((px - x)**2 + (py - y)**2)
                    if distance <= radius:
                        color = QColor(image.pixel(px, py))
                        if self._is_color_close(color, target_color):
                            painter.setPen(QPen(replace_color, 1))
                            painter.drawPoint(px, py)
    
    def _is_color_close(self, color1, color2, tolerance=50):
        """判断颜色是否相近"""
        r_diff = abs(color1.red() - color2.red())
        g_diff = abs(color1.green() - color2.green())
        b_diff = abs(color1.blue() - color2.blue())
        a_diff = abs(color1.alpha() - color2.alpha())
        total_diff = r_diff + g_diff + b_diff + a_diff
        return total_diff <= tolerance


class AirbrushTool(BaseTool):
    """喷枪工具"""
    def __init__(self, controller):
        super().__init__(controller)
        self.spray_timer = QTimer()
        self.spray_timer.timeout.connect(self._spray_paint)
        self.last_spray_pos = None
    
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.drawing = True
            self.last_spray_pos = QPointF(image_pos.x(), image_pos.y())
            
            self._spray_paint()
            self.spray_timer.start(50)  # 20次/秒
    
    def mouse_move(self, event, image_pos):
        super().mouse_move(event, image_pos)
        if self.drawing and (event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)):
            self.last_spray_pos = QPointF(image_pos.x(), image_pos.y())
    
    def mouse_release(self, event, image_pos):
        super().mouse_release(event, image_pos)
        if self.drawing:
            self.drawing = False
            self.spray_timer.stop()
            self.last_spray_pos = None
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
            self.reset_states()
    
    def _spray_paint(self):
        if not self.last_spray_pos:
            return
        
        def do_draw(painter):
            size = self.controller.get_current_size()
            opacity = self.controller.get_current_opacity() / 100.0
            color = self._get_drawing_color()
            radius = size // 2
            center_x, center_y = self.last_spray_pos.x(), self.last_spray_pos.y()
            
            for _ in range(max(1, radius)):
                angle = random.random() * 2 * math.pi
                distance = random.random() * radius
                px = int(center_x + distance * math.cos(angle))
                py = int(center_y + distance * math.sin(angle))
                
                particle_size = 1 + random.random() * 2
                particle_opacity = opacity * (0.3 + random.random() * 0.7)
                
                painter.setOpacity(particle_opacity)
                painter.setPen(QPen(color, particle_size))
                painter.drawPoint(px, py)
        
        save_history = True
        self.controller.draw_on_active_layer(do_draw, save_history)


class FillTool(BaseTool):
    """填充工具"""
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if not self.controller.layers or self.controller.active_layer_index < 0:
            return
        
        fill_color = self.controller.get_current_bg_color() if self.tool_state['mouse_button'] == 'right' else self.controller.get_current_fg_color()
        x = int(image_pos.x())
        y = int(image_pos.y())
        
        active_layer = self.controller.layers[self.controller.active_layer_index]
        image = active_layer['image']
        
        if x < 0 or x >= image.width() or y < 0 or y >= image.height():
            return
        
        target_color = QColor(image.pixel(x, y))
        
        def do_draw(painter):
            self._flood_fill_draw(painter, image, x, y, target_color, fill_color)
        
        save_history = True
        self.controller.draw_on_active_layer(do_draw, save_history)
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("填充完成")
    
    def _flood_fill_draw(self, painter, image, start_x, start_y, target_color, fill_color):
        """洪水填充算法"""
        width = image.width()
        height = image.height()
        visited = [[False for _ in range(height)] for _ in range(width)]
        stack = [(start_x, start_y)]
        
        if self._colors_equal(target_color, fill_color):
            return
        
        while stack:
            x, y = stack.pop()
            if x < 0 or x >= width or y < 0 or y >= height or visited[x][y]:
                continue
            
            current_color = QColor(image.pixel(x, y))
            if not self._colors_equal(current_color, target_color):
                continue
            
            visited[x][y] = True
            painter.setPen(QPen(fill_color, 1))
            painter.drawPoint(x, y)
            
            if x > 0:
                stack.append((x-1, y))
            if x < width - 1:
                stack.append((x+1, y))
            if y > 0:
                stack.append((x, y-1))
            if y < height - 1:
                stack.append((x, y+1))
    
    def _colors_equal(self, color1, color2, tolerance=10):
        """判断颜色是否相等(带容差)"""
        return (abs(color1.red() - color2.red()) <= tolerance and
                abs(color1.green() - color2.green()) <= tolerance and
                abs(color1.blue() - color2.blue()) <= tolerance and
                abs(color1.alpha() - color2.alpha()) <= tolerance)


class ShapeDrawingTool(BaseTool):
    """几何形状绘制工具基类"""
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.start_pos = QPointF(image_pos.x(), image_pos.y())
            self.end_pos = self.start_pos
            self.drawing = True
            self._draw_preview()
    
    def mouse_move(self, event, image_pos):
        super().mouse_move(event, image_pos)
        if self.drawing and event.buttons():
            self.end_pos = QPointF(image_pos.x(), image_pos.y())
            if self.tool_state['is_shift_pressed']:
                x, y = self._apply_constraint(
                    self.start_pos.x(), self.start_pos.y(),
                    self.end_pos.x(), self.end_pos.y(),
                    self._get_constraint_type()
                )
                self.end_pos = QPointF(x, y)
            self._draw_preview()
    
    def mouse_release(self, event, image_pos):
        super().mouse_release(event, image_pos)
        if self.drawing:
            self.drawing = False
            self._commit()
            if hasattr(self.controller, 'temp_pixmap'):
                self.controller.temp_pixmap = None
                if self.controller.canvas:
                    self.controller.canvas.update()
            self.reset_states()
    
    def key_press(self, event):
        """处理按键事件"""
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()
            return True
        return False
    
    def _get_constraint_type(self):
        return 'square'
    
    def _should_fill(self):
        return self.tool_state['is_ctrl_pressed']
    
    def _draw_preview(self):
        """绘制预览"""
        if not self.controller or not self.controller.current_image:
            return
        
        canvas_size = self.controller.current_image.size()
        if canvas_size.width() <= 0 or canvas_size.height() <= 0:
            return
        
        if not self.start_pos or not self.end_pos:
            return
        
        # 清除之前的预览
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
        
        # 创建临时图像
        temp_image = QImage(canvas_size, QImage.Format.Format_ARGB32_Premultiplied)
        if temp_image.isNull():
            return
            
        temp_image.fill(QColor(0, 0, 0, 0))
        
        # 创建 QPainter
        painter = QPainter()
        if not painter.begin(temp_image):
            return
        
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            size = self.controller.get_current_size()
            user_opacity = self.controller.get_current_opacity() / 100.0
            preview_opacity = user_opacity * 0.5
            
            border_color = self._get_drawing_color()
            fill_color = self.controller.get_current_bg_color() if self.tool_state['mouse_button'] == 'left' else self.controller.get_current_fg_color()
            
            if self._should_fill():
                painter.setBrush(QBrush(fill_color))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setOpacity(preview_opacity)
                self._draw_shape(painter)
                
                if size > 0:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    pen = QPen(border_color, size)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(pen)
                    painter.setOpacity(preview_opacity)
                    self._draw_shape(painter)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                pen = QPen(border_color, size)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setOpacity(preview_opacity)
                self._draw_shape(painter)
        finally:
            painter.end()
        
        self.controller.temp_pixmap = QPixmap.fromImage(temp_image)
        if self.controller.canvas:
            self.controller.canvas.update()
    
    def _draw_shape(self, painter):
        """由子类实现具体的形状绘制"""
        pass
    
    def _commit(self):
        def draw_shape(painter):
            size = self.controller.get_current_size()
            user_opacity = self.controller.get_current_opacity() / 100.0
            
            border_color = self._get_drawing_color()
            fill_color = self.controller.get_current_bg_color() if self.tool_state['mouse_button'] == 'left' else self.controller.get_current_fg_color()
            
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setOpacity(user_opacity)
            
            if self._should_fill():
                painter.setBrush(QBrush(fill_color))
                painter.setPen(Qt.PenStyle.NoPen)
                self._draw_shape(painter)
                
                if size > 0:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    pen = QPen(border_color, size)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(pen)
                    self._draw_shape(painter)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                pen = QPen(border_color, size)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                self._draw_shape(painter)
        
        save_history = True
        self.controller.draw_on_active_layer(draw_shape, save_history)


class LineTool(ShapeDrawingTool):
    """直线工具"""
    def _get_constraint_type(self):
        return 'line'
    
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            painter.drawLine(int(self.start_pos.x()), int(self.start_pos.y()), 
                           int(self.end_pos.x()), int(self.end_pos.y()))


class RectangleTool(ShapeDrawingTool):
    """矩形工具"""
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            x1 = int(min(self.start_pos.x(), self.end_pos.x()))
            y1 = int(min(self.start_pos.y(), self.end_pos.y()))
            x2 = int(max(self.start_pos.x(), self.end_pos.x()))
            y2 = int(max(self.start_pos.y(), self.end_pos.y()))
            painter.drawRect(x1, y1, x2 - x1, y2 - y1)


class EllipseTool(ShapeDrawingTool):
    """椭圆工具"""
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            x1 = int(min(self.start_pos.x(), self.end_pos.x()))
            y1 = int(min(self.start_pos.y(), self.end_pos.y()))
            x2 = int(max(self.start_pos.x(), self.end_pos.x()))
            y2 = int(max(self.start_pos.y(), self.end_pos.y()))
            painter.drawEllipse(x1, y1, x2 - x1, y2 - y1)


class RoundedRectTool(ShapeDrawingTool):
    """圆角矩形工具"""
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            x1 = int(min(self.start_pos.x(), self.end_pos.x()))
            y1 = int(min(self.start_pos.y(), self.end_pos.y()))
            x2 = int(max(self.start_pos.x(), self.end_pos.x()))
            y2 = int(max(self.start_pos.y(), self.end_pos.y()))
            radius = min(abs(x2 - x1), abs(y2 - y1)) // 4
            painter.drawRoundedRect(x1, y1, x2 - x1, y2 - y1, radius, radius)


class StarTool(ShapeDrawingTool):
    """五角星工具"""
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            x1, y1 = self.start_pos.x(), self.start_pos.y()
            x2, y2 = self.end_pos.x(), self.end_pos.y()
            center_x, center_y = (x1 + x2) / 2, (y1 + y2) / 2
            outer_rx = abs(x2 - x1) / 2
            outer_ry = abs(y2 - y1) / 2
            inner_rx = outer_rx * 0.38
            inner_ry = outer_ry * 0.38
            
            points = []
            for i in range(10):
                angle = math.pi / 2 + i * math.pi / 5
                if i % 2 == 0:
                    px = center_x + outer_rx * math.cos(angle)
                    py = center_y - outer_ry * math.sin(angle)
                else:
                    px = center_x + inner_rx * math.cos(angle)
                    py = center_y - inner_ry * math.sin(angle)
                points.append(QPoint(int(px), int(py)))
            
            if points:
                polygon = QPolygon()
                for point in points:
                    polygon.append(point)
                painter.drawPolygon(polygon)


class PolygonTool(ShapeDrawingTool):
    """多边形工具"""
    def __init__(self, controller):
        super().__init__(controller)
        self.polygon_sides = 5
    
    def _draw_shape(self, painter):
        if self.start_pos and self.end_pos:
            x1, y1 = self.start_pos.x(), self.start_pos.y()
            x2, y2 = self.end_pos.x(), self.end_pos.y()
            center_x, center_y = (x1 + x2) / 2, (y1 + y2) / 2
            radius_x = abs(x2 - x1) / 2
            radius_y = abs(y2 - y1) / 2
            
            points = []
            for i in range(self.polygon_sides):
                angle_deg = 90 + i * (360 / self.polygon_sides)
                angle_rad = math.radians(angle_deg)
                px = center_x + radius_x * math.cos(angle_rad)
                py = center_y + radius_y * math.sin(angle_rad)
                points.append(QPoint(int(px), int(py)))
            
            if points:
                polygon = QPolygon()
                for point in points:
                    polygon.append(point)
                painter.drawPolygon(polygon)


class CurveTool(BaseTool):
    """曲线工具 - 使用Catmull-Rom样条"""
    def __init__(self, controller):
        super().__init__(controller)
        self.control_points = []
        self.is_drawing = False
        self.drawing_color = None
        self.is_closed = False
        self.initial_button = None
    
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        x, y = int(image_pos.x()), int(image_pos.y())
        
        if event.button() == Qt.MouseButton.RightButton:
            if self.is_drawing:
                self._commit_curve()
            else:
                self.initial_button = 'right'
                self.drawing_color = self.controller.get_current_bg_color()
                self.control_points = [(x, y)]
                self.is_drawing = True
                self.is_closed = False
            return
        
        if not self.is_drawing:
            if event.button() == Qt.MouseButton.LeftButton:
                self.initial_button = 'left'
                self.drawing_color = self.controller.get_current_fg_color()
            else:
                return
            
            self.control_points = [(x, y)]
            self.is_drawing = True
            self.is_closed = False
        else:
            if event.button() == Qt.MouseButton.LeftButton:
                self.control_points.append((x, y))
        
        self._update_preview()
    
    def key_press(self, event):
        """处理按键事件"""
        if not self.is_drawing:
            return False
        
        if event.key() == Qt.Key.Key_C:
            self.is_closed = not self.is_closed
            self._update_preview()
            if self.controller and hasattr(self.controller, 'status_updated'):
                self.controller.status_updated.emit(f"曲线{'已封闭' if self.is_closed else '已开放'}")
            return True
        elif event.key() == Qt.Key.Key_Enter or event.key() == Qt.Key.Key_Return:
            self._commit_curve()
            return True
        elif event.key() == Qt.Key.Key_Escape:
            self.cancel()
            return True
        
        return False
    
    def _catmull_rom_spline(self, points, closed=False, num_points=20):
        """生成Catmull-Rom样条曲线"""
        if len(points) < 2:
            return []
        
        result = []
        n = len(points)
        
        if closed:
            pts = [(points[-1][0], points[-1][1])] + points + [(points[0][0], points[0][1]), (points[1][0], points[1][1])]
        else:
            pts = [(points[0][0], points[0][1])] + points + [(points[-1][0], points[-1][1])]
        
        for i in range(1 if closed else 1, n + (1 if closed else 0)):
            p0 = pts[i-1]
            p1 = pts[i]
            p2 = pts[i+1]
            p3 = pts[i+2]
            
            for t in range(num_points + 1):
                t_norm = t / num_points
                t2 = t_norm * t_norm
                t3 = t2 * t_norm
                
                x = 0.5 * ((2 * p1[0]) +
                          (-p0[0] + p2[0]) * t_norm +
                          (2*p0[0] - 5*p1[0] + 4*p2[0] - p3[0]) * t2 +
                          (-p0[0] + 3*p1[0] - 3*p2[0] + p3[0]) * t3)
                
                y = 0.5 * ((2 * p1[1]) +
                          (-p0[1] + p2[1]) * t_norm +
                          (2*p0[1] - 5*p1[1] + 4*p2[1] - p3[1]) * t2 +
                          (-p0[1] + 3*p1[1] - 3*p2[1] + p3[1]) * t3)
                
                result.append((int(x), int(y)))
        
        return result
    
    def _update_preview(self):
        """更新预览"""
        if not self.controller or not self.controller.current_image:
            return
        
        if len(self.control_points) < 2:
            return
        
        # 清除之前的预览
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
        
        canvas_size = self.controller.current_image.size()
        if canvas_size.width() <= 0 or canvas_size.height() <= 0:
            return
        
        # 创建临时图像
        temp_image = QImage(canvas_size, QImage.Format.Format_ARGB32_Premultiplied)
        if temp_image.isNull():
            return
            
        temp_image.fill(QColor(0, 0, 0, 0))
        
        # 创建 QPainter
        painter = QPainter()
        if not painter.begin(temp_image):
            return
        
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            size = self.controller.get_current_size()
            user_opacity = self.controller.get_current_opacity() / 100.0
            preview_opacity = user_opacity * 0.5
            
            color = self.drawing_color if self.drawing_color else self.controller.get_current_fg_color()
            pen = QPen(color, size)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            
            painter.setPen(pen)
            painter.setOpacity(preview_opacity)
            
            # 绘制控制点
            for point in self.control_points:
                painter.drawEllipse(QPointF(point[0], point[1]), 2, 2)
            
            # 绘制曲线
            if len(self.control_points) >= 2:
                spline_points = self._catmull_rom_spline(self.control_points, self.is_closed)
                
                if spline_points:
                    for i in range(len(spline_points) - 1):
                        p1 = spline_points[i]
                        p2 = spline_points[i + 1]
                        painter.drawLine(p1[0], p1[1], p2[0], p2[1])
        finally:
            painter.end()
        
        self.controller.temp_pixmap = QPixmap.fromImage(temp_image)
        
        if self.controller.canvas:
            self.controller.canvas.update()
    
    def _commit_curve(self):
        """提交曲线"""
        if len(self.control_points) < 2:
            self.cancel()
            return
        
        def draw_curve(painter):
            size = self.controller.get_current_size()
            user_opacity = self.controller.get_current_opacity() / 100.0
            color = self.drawing_color if self.drawing_color else self.controller.get_current_fg_color()
            
            pen = QPen(color, size)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            
            painter.setPen(pen)
            painter.setOpacity(user_opacity)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            if len(self.control_points) >= 2:
                spline_points = self._catmull_rom_spline(self.control_points, self.is_closed)
                
                if spline_points:
                    for i in range(len(spline_points) - 1):
                        p1 = spline_points[i]
                        p2 = spline_points[i + 1]
                        painter.drawLine(p1[0], p1[1], p2[0], p2[1])
        
        save_history = True
        self.controller.draw_on_active_layer(draw_curve, save_history)
        
        self.control_points = []
        self.is_drawing = False
        self.drawing_color = None
        self.is_closed = False
        
        if hasattr(self.controller, 'temp_pixmap'):
            self.controller.temp_pixmap = None
            if self.controller.canvas:
                self.controller.canvas.update()
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("曲线绘制完成")
    
    def cancel(self):
        """取消绘制"""
        super().cancel()
        self.control_points = []
        self.is_drawing = False
        self.drawing_color = None
        self.is_closed = False


# ===================== 从补丁中移植的TextTool =====================
class TextTool(BaseTool):
    """文字工具 - 从补丁中移植"""
    def mouse_press(self, event, pos):
        """鼠标按下 - 从补丁中移植的简化版本"""
        super().mouse_press(event, pos)
        
        if event.button() == Qt.MouseButton.LeftButton:
            # 从补丁中移植的简化版本
            try:
                from text_dialog import TextDialog
                # 获取颜色
                if (self.controller.main_window and 
                    hasattr(self.controller.main_window, 'property_panel')):
                    color = self.controller.main_window.property_panel.fg_button.color
                else:
                    color = QColor("black")
                    
                dialog = TextDialog(initial_color=color, parent=self.controller.main_window)
                
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    text, font, color, scale, rotate = dialog.get_text_properties()
                    if text:
                        self._add_text_to_image(text, font, color, pos, scale, rotate)
            except ImportError:
                # 如果text_dialog不存在，使用简化版本
                self._add_text_to_image("新文字", QFont("Arial", 24), QColor("black"), pos, 1.0, 0.0)
    
    def _add_text_to_image(self, text, font, color, pos, scale, rotate):
        """添加文字到图像 - 从补丁中移植"""
        def draw_text(painter):
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            
            # 应用变换
            center_x = pos.x()
            center_y = pos.y()
            
            painter.save()
            painter.translate(center_x, center_y)
            painter.rotate(rotate)
            painter.scale(scale, scale)
            painter.translate(-center_x, -center_y)
            
            painter.setFont(font)
            painter.setPen(color)
            
            # 绘制文字
            painter.drawText(QPointF(pos.x(), pos.y()), text)
            painter.restore()
        
        save_history = True
        self.controller.draw_on_active_layer(draw_text, save_history)
        
        if self.controller and hasattr(self.controller, 'status_updated'):
            self.controller.status_updated.emit("文字已添加")


class PickerTool(BaseTool):
    """取色工具"""
    def mouse_press(self, event, image_pos):
        super().mouse_press(event, image_pos)
        if not self.controller.layers or self.controller.active_layer_index < 0:
            if self.controller and hasattr(self.controller, 'status_updated'):
                self.controller.status_updated.emit("没有可操作的图层")
            return
        
        x = int(image_pos.x())
        y = int(image_pos.y())
        composite_image = self.controller.current_image
        
        if not composite_image:
            return
        
        if x < 0 or x >= composite_image.width() or y < 0 or y >= composite_image.height():
            return
        
        pixel_color = QColor(composite_image.pixel(x, y))
        
        if event.button() == Qt.MouseButton.LeftButton:
            self._set_foreground_color(pixel_color)
        elif event.button() == Qt.MouseButton.RightButton:
            self._set_background_color(pixel_color)
    
    def _set_foreground_color(self, color):
        if hasattr(self.controller, 'main_window') and self.controller.main_window:
            if hasattr(self.controller.main_window, 'property_panel'):
                self.controller.main_window.property_panel.fg_button.set_color(color)
                self.controller.main_window.property_panel.foreground_color_changed.emit(color)
    
    def _set_background_color(self, color):
        if hasattr(self.controller, 'main_window') and self.controller.main_window:
            if hasattr(self.controller.main_window, 'property_panel'):
                self.controller.main_window.property_panel.bg_button.set_color(color)
                self.controller.main_window.property_panel.background_color_changed.emit(color)