# Standard librairies
import typing

# 3rd party packages
import matplotlib
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
from qtpy import QtCore, QtWidgets, QtGui

# Global variables
scale = 1.0
x_mouse_coord = 0
y_mouse_coord = 0

matplotlib.use('QtAgg')

class WMainWindow(QtWidgets.QMainWindow):
    global scale
    i2c_drop_event = QtCore.Signal(pd.DataFrame)

    def __init__(self, *args, **kwargs):
        QtWidgets.QMainWindow.__init__(self, *args, **kwargs)
        self.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)  # | QtCore.Qt.WindowType.WindowStaysOnTopHint)
        stylesheet = f"""
WMainWindow{{background-color:white; color:black}}
QTabWidget:pane{{border: 1px solid lightgray;top:-1px;background-color: white;}}
QTabWidget:tab-bar{{subcontrol-origin: border;subcontrol-position: top left;}}
QTabBar:tab{{background-color: whitesmoke;border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:!selected:hover{{background-color: rgb(230,230,230);border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:selected{{background-color: white;margin-bottom: -1px;border-width: {scale*2}px 1px 1px 1px;border-style: solid;border-color: rgb(0,121,144) lightgray lightgray lightgray;}}
                           
QSpinBox{{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QSpinBox:hover{{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}}
QSpinBox:disabled{{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}}
QSpinBox:!hover:focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QSpinBox:hover:focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke;}}
QSpinBox:up-button{{subcontrol-origin: border;subcontrol-position: top right;background-color:rgba(255,255,255,0);width:{scale*17}px}}
QSpinBox:up-button:hover{{subcontrol-origin: border;subcontrol-position: top right;background-color:rgba(0,121,144,20);width:{scale*17}px}}
QSpinBox:up-arrow{{border-image: url(":/images/up-arrow.png");}}
QSpinBox:up-arrow:disabled{{border-image: url("");}}
QSpinBox:down-button{{subcontrol-origin: border;subcontrol-position: bottom right;background-color:rgba(255,255,255,0);width:{scale*17}px}}
QSpinBox:down-button:hover{{subcontrol-origin: border;subcontrol-position: bottom right;background-color:rgba(0,121,144,20);width:{scale*17}px}}
QSpinBox:down-arrow{{border-image: url(":/images/down-arrow.png");}}
QSpinBox:down-arrow:disabled{{border-image: url("");}}
                           
QComboBox{{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QComboBox:hover{{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}}
QComboBox:disabled{{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}}
QComboBox:!hover::focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QComboBox:hover::focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke;}}
QComboBox:drop-down:button{{background-color: rgba(255,255,255,0);width: {scale*22}px;}}
QComboBox:down-arrow{{border-image: url(":/images/down-arrow.png");width:{scale*22}px;height:{scale*40/64*22}px;}}
""" if not QtGui.QPixmap(":/images/down-arrow.png").isNull() else f"""
WMainWindow{{background-color:white; color:black}}
QTabWidget:pane{{border: 1px solid lightgray;top:-1px;background-color: white;}}
QTabWidget:tab-bar{{subcontrol-origin: border;subcontrol-position: top left;}}
QTabBar:tab{{background-color: whitesmoke;border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:!selected:hover{{background-color: rgb(230,230,230);border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:selected{{background-color: white;margin-bottom: -1px;border-width: {scale*2}px 1px 1px 1px;border-style: solid;border-color: rgb(0,121,144) lightgray lightgray lightgray;}}
"""
        self.setStyleSheet(stylesheet)


    def resize_window(self):
        global scale
        new_scale_max = max([self.height() / 720, self.width() / 1280])
        new_scale_min = min([self.height() / 720, self.width() / 1280])

        if (scale == new_scale_max) & (scale == new_scale_min):
            return

        if abs(new_scale_max - scale) > abs(new_scale_min - scale):
            scale=new_scale_max
        else:
            scale=new_scale_min

        screen_geometry = self.screen().geometry()
        if scale * 1280 > screen_geometry.width():
            scale = screen_geometry.width()/1280
        elif scale * 720 > screen_geometry.height():
            scale = screen_geometry.height()/720
        self.update()
        
    def update(self):
        for widget in self.findChildren(QtWidgets.QWidget):
            try:
                if widget.property("initial_geometry") is None: continue
                g = widget.property("initial_geometry")
                widget.setGeometry(QtCore.QRect(int(g.left() * scale), int(g.top() * scale), int(g.width() * scale), int(g.height() * scale)))
                if widget.property("initial_fontsize") > 0:
                    font = widget.font()
                    font.setPointSizeF(widget.property("initial_fontsize") * scale)
                    widget.setFont(font)
                if isinstance(widget, QtWidgets.QPushButton):
                    widget.setIconSize(QtCore.QSize(int(g.width() * scale), int(g.height() * scale)))
            except Exception as err:
                print(f"{widget} error: {err}")
                continue

        self.setGeometry(self.x(), self.y(), int(scale*1280), int(scale*720))
        if self.geometry().y() < 0:
            self.move(self.geometry().x(), 0)

        stylesheet = f"""
WMainWindow{{background-color:white; color:black}}
QTabWidget:pane{{border: 1px solid lightgray;top:-1px;background-color: white;}}
QTabWidget:tab-bar{{subcontrol-origin: border;subcontrol-position: top left;}}
QTabBar:tab{{background-color: whitesmoke;border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:!selected:hover{{background-color: rgb(230,230,230);border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:selected{{background-color: white;margin-bottom: -1px;border-width: {scale*2}px 1px 1px 1px;border-style: solid;border-color: rgb(0,121,144) lightgray lightgray lightgray;}}
                           
QSpinBox{{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QSpinBox:hover{{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}}
QSpinBox:disabled{{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}}
QSpinBox:!hover:focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QSpinBox:hover:focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke;}}
QSpinBox:up-button{{subcontrol-origin: border;subcontrol-position: top right;background-color:rgba(255,255,255,0);width:{scale*17}px}}
QSpinBox:up-button:hover{{subcontrol-origin: border;subcontrol-position: top right;background-color:rgba(0,121,144,20);width:{scale*17}px}}
QSpinBox:up-arrow{{border-image: url(":/images/up-arrow.png");}}
QSpinBox:up-arrow:disabled{{border-image: url("");}}
QSpinBox:down-button{{subcontrol-origin: border;subcontrol-position: bottom right;background-color:rgba(255,255,255,0);width:{scale*17}px}}
QSpinBox:down-button:hover{{subcontrol-origin: border;subcontrol-position: bottom right;background-color:rgba(0,121,144,20);width:{scale*17}px}}
QSpinBox:down-arrow{{border-image: url(":/images/down-arrow.png");}}
QSpinBox:down-arrow:disabled{{border-image: url("");}}
                           
QComboBox{{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QComboBox:hover{{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}}
QComboBox:disabled{{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}}
QComboBox:!hover::focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}}
QComboBox:hover::focus{{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke;}}
QComboBox:drop-down:button{{background-color: rgba(255,255,255,0);width: {scale*22}px;}}
QComboBox:down-arrow{{border-image: url(":/images/down-arrow.png");width:{scale*22}px;height:{scale*40/64*22}px;}}
""" if not QtGui.QPixmap(":/images/down-arrow.png").isNull() else f"""
WMainWindow{{background-color:white; color:black}}
QTabWidget:pane{{border: 1px solid lightgray;top:-1px;background-color: white;}}
QTabWidget:tab-bar{{subcontrol-origin: border;subcontrol-position: top left;}}
QTabBar:tab{{background-color: whitesmoke;border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:!selected:hover{{background-color: rgb(230,230,230);border-width: 0px 0px 1px 0px; border-style: solid; border-color: lightgray;padding: 2px 10px 2px 10px;}}
QTabBar:tab:selected{{background-color: white;margin-bottom: -1px;border-width: {scale*2}px 1px 1px 1px;border-style: solid;border-color: rgb(0,121,144) lightgray lightgray lightgray;}}
"""
        self.setStyleSheet(stylesheet)

    def dragEnterEvent(self, a0: QtGui.QDragEnterEvent | None) -> None:
        if a0.mimeData().hasText():
            a0.accept()
        else:
            a0.ignore()
    
    def dropEvent(self, a0: QtGui.QDropEvent | None) -> None:
        data = pd.read_csv(a0.mimeData().text())
        try:
            if data.columns.values.tolist() == ['add', 'subadd', 'data']:
                data = pd.read_csv(a0.mimeData().text(), index_col=None, dtype={"add": int, "subadd": int, "data": str})
                self.i2c_drop_event.emit(data)
        except Exception as err:
            print(err)
    

class WTopBar(QtWidgets.QWidget):
    def __init__(self, *args, **kwargs):
        QtWidgets.QWidget.__init__(self, *args, **kwargs)

    def mousePressEvent(self, a0: QtGui.QMouseEvent | None) -> None:
        global x_mouse_coord
        global y_mouse_coord
        x_mouse_coord = a0.position().x()
        y_mouse_coord = a0.position().y()
        return super().mousePressEvent(a0)

    def mouseMoveEvent(self, a0: QtGui.QMouseEvent | None) -> None:
        global x_mouse_coord
        global y_mouse_coord
        self.window().move(int(a0.globalPosition().x() - x_mouse_coord), int(a0.globalPosition().y() - y_mouse_coord))
        return super().mouseMoveEvent(a0)
    

class WSizeGrip(QtWidgets.QWidget):
    def __init__(self, *args, **kwargs):
        QtWidgets.QWidget.__init__(self, *args, **kwargs)

    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        w = self.width()
        painter = QtGui.QPainter()
        painter.begin(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(255,255,255)))
        painter.drawEllipse(int(w-4), int(w-4), 2, 2)
        painter.drawEllipse(int(w-8), int(w-4), 2, 2)
        painter.drawEllipse(int(w-4), int(w-8), 2, 2)
        painter.drawEllipse(int(w-12), int(w-4), 2, 2)
        painter.drawEllipse(int(w-4), int(w-12), 2, 2)
        painter.drawEllipse(int(w-8), int(w-8), 2, 2)

        painter.end()
        return super().paintEvent(a0)

    def mouseReleaseEvent(self, a0: QtGui.QMouseEvent | None) -> None:
        WMainWindow.resize_window(self.window())
        return super().mouseReleaseEvent(a0)

    def mouseMoveEvent(self, a0: QtGui.QMouseEvent | None) -> None:
        global x_mouse_coord
        global y_mouse_coord
        x_mouse_coord = a0.globalPosition().x()
        y_mouse_coord = a0.globalPosition().y()
        w = int(x_mouse_coord - self.window().x())
        h = int(y_mouse_coord - self.window().y())
        new_scale_max = max([h / 720, w / 1280])
        new_scale_min = min([h / 720, w / 1280])
        if abs(new_scale_max - scale) > abs(new_scale_min - scale):
            scale_temp=new_scale_max
        else:
            scale_temp=new_scale_min

        self.window().setGeometry(self.window().x(), self.window().y(), int(scale_temp*1280), int(scale_temp*720))
        return super().mouseMoveEvent(a0)


class WConnectButton(QtWidgets.QPushButton):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QPushButton.__init__(self, *args, **kwargs)
        self.setProperty("help", QtCore.QCoreApplication.translate("MainWindow", "Click to connect."))
        self.setProperty("status", 1)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)

    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.property("status") == 0:
            if not self.underMouse():
                self.draw_connected(a0, painter)
            else:
                self.draw_hover_connected(a0, painter)
        else:
            if not self.underMouse():
                self.draw_disconnected(a0, painter)
            else:
                self.draw_hover_disconnected(a0, painter)
        painter.end()

    def draw_connected(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        correction = 1-w%2

        # draw white background
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(0, 0, w, h)        
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        # draw W with colors
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor("#1d1d1b")), 0.055*w, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(w*0.3), int(h*0.31), int(w*0.4), int(h*0.6))
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor('#1d7968')), 0.055*w, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(w*0.4), int(h*0.6), int(w*0.5), int(h*0.3))
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor('#007990')), 0.055*w, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(w*0.5), int(h*0.3), int(w*0.6), int(h*0.6))
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor('#024167')), 0.055*w, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(w*0.6), int(h*0.6), int(w*0.705), int(h*0.3))
        # draw top left circle
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor("#1d1d1b")), w*0.025))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(255,255,255)))
        painter.drawEllipse(int(w*0.3-w*0.06/2+correction), int(h*0.3-w*0.025/2), int(w*0.08-w*0.02), int(h*0.08-w*0.02))
        # draw drop 1
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QBrush(QtGui.QColor('#005434')))
        painter.drawEllipse(int(w*0.4-w*0.0275+correction), int(h*0.6-w*0.0275), int(w*0.055), int(w*0.055))
        path1 = QtGui.QPainterPath()
        path1.moveTo(int(w*0.4-w*0.0275+correction), int(h*0.6))
        path1.lineTo(int(w*0.4+w*0.0275), int(h*0.6))
        path1.lineTo(int(w*0.4), int(h*0.6-w*0.086))
        painter.fillPath (path1, QtGui.QBrush(QtGui.QColor ('#005434')))
        # draw drop 2
        painter.setBrush(QtGui.QBrush(QtGui.QColor('#222046')))
        painter.drawEllipse(int(w*0.6-w*0.0275+correction), int(h*0.6-w*0.0275), int(w*0.055), int(w*0.055))
        path2 = QtGui.QPainterPath()
        path2.moveTo(int(w*0.6-w*0.0275+correction), int(h*0.6))
        path2.lineTo(int(w*0.6+w*0.0275), int(h*0.6))
        path2.lineTo(int(w*0.6), int(h*0.6-w*0.086))
        painter.fillPath (path2, QtGui.QBrush(QtGui.QColor ('#222046')))
        # draw drop 3
        painter.setBrush(QtGui.QBrush(QtGui.QColor('#005434')))
        painter.drawEllipse(int(w*0.5-w*0.0275+correction), int(h*0.3-w*0.0275), int(w*0.055), int(w*0.055))
        path3 = QtGui.QPainterPath()
        path3.moveTo(int(w*0.5-w*0.0275+correction), int(h*0.3))
        path3.lineTo(int(w*0.5+w*0.0275), int(h*0.3))
        path3.lineTo(int(w*0.5), int(h*0.3+w*0.086))
        painter.fillPath (path3, QtGui.QBrush(QtGui.QColor ('#005434')))
    
    def draw_hover_connected(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()

        self.draw_connected(event, painter)
        
        # white overlay
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,50))))
        painter.drawRect(0,0,w,h)

    def draw_disconnected(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(0, 0, w, h)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(200,50,50)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(200,50,50))))
        painter.drawEllipse(int(w*0.1), int(h*0.1), int(w*0.8), int(h*0.8))
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), w*0.0606, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawArc(QtCore.QRect(int(w*0.25), int(h*0.25), int(w*0.5), int(h*0.5)), 120*16, 300*16)
        painter.drawLine(int(w*0.5), int(h*0.2), int(w*0.5), int(h*0.4))
        
    def draw_hover_disconnected(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(0, 0, w, h)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(225,75,75)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(225,75,75))))
        painter.drawEllipse(int(w*0.1), int(h*0.1), int(w*0.8), int(h*0.8))
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), w*0.0606, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.drawArc(QtCore.QRect(int(w*0.25), int(h*0.25), int(w*0.5), int(h*0.5)), 120*16, 300*16)
        painter.drawLine(int(w*0.5), int(h*0.2), int(w*0.5), int(h*0.4))


class WLed(QtWidgets.QLabel):
    def __init__(self, *args, **kwargs):
        QtWidgets.QLabel.__init__(self, *args, **kwargs)
        self.state = -1

    def set_state(self, state):
        """
        1: set ON (green)
        0: set OFF (red)
        else (typ. -1): /
        """
        self.state = state
        self.repaint()

    def paintEvent(self, a0):
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.state == 1:
            self.paint_on(a0, painter)
        elif self.state == 0:
            self.paint_off(a0, painter)
        else:
            self.paint_hz(a0, painter)
        painter.end()
        return QtWidgets.QWidget().paintEvent(a0)
    
    def paint_on(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(29,121,104)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(29,121,104))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(1, 1, r, r), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def paint_off(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(200,50,50)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(200,50,50))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)
        
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(1, 1, r, r), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def paint_hz(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor("gainsboro")), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor("gainsboro"))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)
    
class WLed2(QtWidgets.QLabel):
    def __init__(self, *args, **kwargs):
        QtWidgets.QLabel.__init__(self, *args, **kwargs)
        self.state = -1

    def set_state(self, state):
        """
        1: set high (weeroc blue)
        0: set OFF (white)
        else (typ. -1): gray
        """
        self.state = state
        self.repaint()

    def paintEvent(self, a0):
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.state == 1:
            self.paint_on(a0, painter)
        elif self.state == 0:
            self.paint_off(a0, painter)
        else:
            self.paint_hz(a0, painter)
        painter.end()
        return QtWidgets.QWidget().paintEvent(a0)
    
    def paint_on(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(1, 1, r, r), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def paint_off(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)
        
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(2,65,103))))
        painter.drawText(QtCore.QRect(1, 1, r, r), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def paint_hz(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor("gainsboro")), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor("gainsboro"))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)
    
class WLedBox(QtWidgets.QCheckBox):
    
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()
    
    def __init__(self, *args, **kwargs):
        QtWidgets.QCheckBox.__init__(self, *args, **kwargs)
        self.state = -1

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)

    def paintEvent(self, a0):
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isChecked():
            self.paint_on(a0, painter)
        else:
            self.paint_off(a0, painter)
        painter.end()
        return QtWidgets.QWidget().paintEvent(a0)
    
    def paint_on(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2-pen_width

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(29,121,104))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(r+pen_width*2), 1, w-int(r+pen_width*2), h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def paint_off(self, a0, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)
        r = min(h,w)-2

        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), pen_width))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(200,50,50))))
        led = QtCore.QRectF(1,1,r,r)
        painter.drawEllipse(led)
        
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(r+pen_width*2), 1, w-int(r+pen_width*2), h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

class WLabel(QtWidgets.QLabel):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QLabel.__init__(self, *args, **kwargs)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
class WSpinBox(QtWidgets.QSpinBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QSpinBox.__init__(self, *args, **kwargs)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
class WPushButton(QtWidgets.QPushButton):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QPushButton.__init__(self, *args, **kwargs)
        self.setStyleSheet("""QPushButton{
background-color: rgb(2,65,103);
color: white;
border: 0px
}
QPushButton:hover{
background-color: rgb(27,90,128);
color: white;
border: 0px
}
QPushButton:pressed{
background-color: rgb(0,121,144);
color: white;
border: 0px
}
QPushButton:checked{
background-color: rgb(0,121,144);
color: white;
border: 0px
}
QPushButton:checked:hover{
background-color: rgb(25,146,169);
color: white;
border: 0px
}"""
)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
class WLineEdit(QtWidgets.QLineEdit):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()
    focus_out = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QLineEdit.__init__(self, *args, **kwargs)
        
        self.default_style = """QLineEdit{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}
QLineEdit:hover{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}
QLineEdit:disabled{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}
QLineEdit:!hover::focus{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white; color: rgb(2,65,103)}
QLineEdit:hover::focus{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;background-color: whitesmoke; color: rgb(0,121,144)}"""

        self.edit_style = """QLineEdit{border-width: 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white;color: gray}
QLineEdit:hover{border-width: 1px; border-style: solid; border-color: white white rgb(0,121,144) white;color: gray;background-color: whitesmoke;}
QLineEdit:disabled{border-width: 1px; border-style: solid; border-color: white white gray white; background-color: whitesmoke; color: gray}
QLineEdit:!hover::focus{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(2,65,103) white; background-color: white;color: gray}
QLineEdit:hover::focus{border-width: 2px 1px 2px 1px; border-style: solid; border-color: white white rgb(0,121,144) white;color: gray;background-color: whitesmoke;}"""
        
        self.error_style = "QLineEdit{border: 1px solid red;color: red}"

        self.setStyleSheet(self.default_style)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
    def focusOutEvent(self, event: QtCore.QEvent | None) -> None:
        self.focus_out.emit()
        return super().focusOutEvent(event)
    
class WLineEdit_i2c(WLineEdit):
    def __init__(self, *args, **kwargs):
        WLineEdit.__init__(self, *args, **kwargs)
        uint_validator = QtGui.QIntValidator()
        uint_validator.setRange(0, 99999999)
        self.setValidator(uint_validator)
        self.textChanged.connect(self.text_changed)

    def keyPressEvent(self, a0: QtGui.QKeyEvent | None) -> None:
        if (a0.key() == QtCore.Qt.Key.Key_Return) or (a0.key() ==  QtCore.Qt.Key.Key_Enter):
            self.setStyleSheet(self.default_style)
            self.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        return super().keyPressEvent(a0)
    
    def focusOutEvent(self, event: QtCore.QEvent | None) -> None:
        self.setStyleSheet(self.default_style)
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        self.focus_out.emit()
        return super().focusOutEvent(event)
    
    def text_changed(self):
        if self.text() == '':  return
        self.setStyleSheet(self.edit_style)
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
        if self.property("nbbits") != None:
            max = int(pow(2, self.property("nbbits")) - 1)
            if int(self.text()) > max:
                self.setText(str(max))

class WLineEdit_register(WLineEdit):
    def __init__(self, *args, **kwargs):
        WLineEdit.__init__(self, *args, **kwargs)

        self.setInputMask("BBBBBBBB;•")

    def keyPressEvent(self, a0: QtGui.QKeyEvent | None) -> None:
        if (a0.key() == QtCore.Qt.Key.Key_Return) or (a0.key() ==  QtCore.Qt.Key.Key_Enter):
            self.setStyleSheet(self.default_style)
        else:
            self.setStyleSheet(self.edit_style)
        return super().keyPressEvent(a0)
        
class WLineEdit_int(WLineEdit):
    max = 99999999
    min = -99999999
    step = 1

    def __init__(self, *args, **kwargs):
        WLineEdit.__init__(self, *args, **kwargs)

        uint_validator = QtGui.QIntValidator()
        uint_validator.setRange(-99999999, 99999999)
        self.setValidator(uint_validator)
        self.textChanged.connect(self.text_changed)

    def init(self):
        self.max = self.property("max")
        self.min = self.property("min")
        self.step = self.property("step")
        if self.max is None:
            self.max = 99999999
        if self.min is None:
            self.min = -99999999
        if self.step is None:
            self.step = 1

    def keyPressEvent(self, event: QtGui.QKeyEvent | None) -> None:
        if (event.key() == QtCore.Qt.Key.Key_Enter) or (event.key() == QtCore.Qt.Key.Key_Return):
            if self.text() == "":
                self.setText(str(self.min))
            else:
                self.setText(str(round(int(self.text())/self.step)*self.step))
        return super().keyPressEvent(event)
    
    def focusOutEvent(self, event: QtCore.QEvent | None) -> None:
        if self.text() == "":
            self.setText(str(self.min))
        else:
            self.setText(str(round(int(self.text())/self.step)*self.step))
        self.focus_out.emit()
        return super().focusOutEvent(event)

    def text_changed(self):
        if self.text() == '' or self.text() == '-':  return
        if int(self.text()) > self.max:
            self.setText(str(self.max))
        if int(self.text()) < self.min:
            self.setText(str(self.min))

class WComboBox(QtWidgets.QComboBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()
    i2cdata = []

    def __init__(self, *args, **kwargs):
        QtWidgets.QComboBox.__init__(self, *args, **kwargs)

    def init(self):
        self.i2cdata = []
        if self.itemText(0).find(',') >= 0:
            for i in range(self.count()):
                txt, d = self.itemText(i).split(',')
                self.i2cdata.append(d)
                self.setItemText(i, txt)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)


class WCheckBox(QtWidgets.QCheckBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QCheckBox.__init__(self, *args, **kwargs)
    
    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isChecked():
            if not self.underMouse():
                self.draw_checked(a0, painter)
            else:
                self.draw_hover_checked(a0, painter)
        else:
            if not self.underMouse():
                self.draw_unchecked(a0, painter)
            else:
                self.draw_hover_unchecked(a0, painter)
        painter.end()
        
    def draw_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        indicator_rect = QtCore.QRect(int(pen_width/2), int(pen_width/2 + h/6), int(h/1.5 - pen_width), int(h/1.5 - pen_width))
        painter.drawRect(indicator_rect)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(h, 0, w-h, h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), scale*2, join=QtCore.Qt.PenJoinStyle.RoundJoin, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.drawLine(QtCore.QLineF(indicator_rect.x() + indicator_rect.width()/2.5, indicator_rect.bottom() - pen_width, indicator_rect.x() + indicator_rect.width() - pen_width, indicator_rect.top() + 1.5*pen_width))
        painter.drawLine(QtCore.QLineF(indicator_rect.x() + indicator_rect.width()/2.5, indicator_rect.bottom() - pen_width, indicator_rect.x() + indicator_rect.width() / 3, indicator_rect.top() + indicator_rect.height()/1.8))
        
    def draw_hover_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(27,90,128)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(25,146,169))))
        indicator_rect = QtCore.QRect(pen_width, int(pen_width/2 + h/6), int(h/1.5 - pen_width), int(h/1.5 - pen_width))
        painter.drawRect(indicator_rect)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(h, 0, w-h, h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), scale*2, join=QtCore.Qt.PenJoinStyle.RoundJoin, cap=QtCore.Qt.PenCapStyle.RoundCap))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.drawLine(QtCore.QLineF(indicator_rect.x() + indicator_rect.width()/2.5, indicator_rect.bottom() - pen_width, indicator_rect.x() + indicator_rect.width() - pen_width, indicator_rect.top() + 1.5*pen_width))
        painter.drawLine(QtCore.QLineF(indicator_rect.x() + indicator_rect.width()/2.5, indicator_rect.bottom() - pen_width, indicator_rect.x() + indicator_rect.width() / 3, indicator_rect.top() + indicator_rect.height()/1.8))
        
    def draw_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(pen_width/2), int(pen_width/2 + h/6), int(h/1.5 - pen_width), int(h/1.5 - pen_width))

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(h, 0, w-h, h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        
    def draw_hover_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(pen_width, int(pen_width/2 + h/6), int(h/1.5 - pen_width), int(h/1.5 - pen_width))

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(h, 0, w-h, h), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())


class WCheckBoxOn_i2c(QtWidgets.QCheckBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QCheckBox.__init__(self, *args, **kwargs)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)

    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isChecked():
            if not self.underMouse():
                self.draw_checked(a0, painter)
            else:
                self.draw_hover_checked(a0, painter)
        else:
            if not self.underMouse():
                self.draw_unchecked(a0, painter)
            else:
                self.draw_hover_unchecked(a0, painter)
        painter.end()

    def draw_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,71,54)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(29,121,104))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, 0, w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        
    def draw_hover_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(4,96,79)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(54,146,129))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, -int(pen_width/2), w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def draw_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(150,0,0)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(200,50,50))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, 0, w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        
    def draw_hover_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(175,25,25)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(225,75,75))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, -int(pen_width/2), w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())


class WCheckBoxEn_i2c(QtWidgets.QCheckBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QCheckBox.__init__(self, *args, **kwargs)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)

    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isChecked():
            if not self.underMouse():
                self.draw_checked(a0, painter)
            else:
                self.draw_hover_checked(a0, painter)
        else:
            if not self.underMouse():
                self.draw_unchecked(a0, painter)
            else:
                self.draw_hover_unchecked(a0, painter)
        painter.end()

    def draw_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, 0, w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())
        
    def draw_hover_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(27,90,128)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(25,146,169))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawText(QtCore.QRect(0, -int(pen_width/2), w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def draw_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(2,65,103))))
        painter.drawText(QtCore.QRect(0, 0, w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())

    def draw_hover_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(pen_width/2), int(pen_width/2), w - pen_width, h - pen_width)

        font=painter.font()
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        painter.drawText(QtCore.QRect(0, -int(pen_width/2), w, h), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text())


class WSwitchBox_i2c(QtWidgets.QCheckBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QCheckBox.__init__(self, *args, **kwargs)
    
    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isEnabled():
            if self.isChecked():
                if not self.underMouse():
                    self.draw_checked(a0, painter)
                else:
                    self.draw_hover_checked(a0, painter)
            else:
                if not self.underMouse():
                    self.draw_unchecked(a0, painter)
                else:
                    self.draw_hover_unchecked(a0, painter)
        else:
            if self.isChecked():
                if not self.underMouse():
                    self.draw_checked(a0, painter)
                    self.draw_disabled_overlay(a0, painter)
                else:
                    self.draw_hover_checked(a0, painter)
                    self.draw_disabled_overlay(a0, painter)
            else:
                if not self.underMouse():
                    self.draw_unchecked(a0, painter)
                    self.draw_disabled_overlay(a0, painter)
                else:
                    self.draw_hover_unchecked(a0, painter)
                    self.draw_disabled_overlay(a0, painter)
        painter.end()

    def draw_checked(self, event, painter: QtGui.QPainter):
        w = self.height()
        h = int(self.height() / 2)
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        painter.drawRect(int((w + 1) / 2), int(h / 2), int(w / 2) , h)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,0))))
        painter.drawRect(int(pen_width/2), int(h / 2), w, h)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(w * 1.25), 0, self.width(), w), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text().split(',')[0])
        
    def draw_hover_checked(self, event, painter: QtGui.QPainter):
        w = self.height()
        h = int(self.height() / 2)
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(25,146,169)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(25,146,169))))
        painter.drawRect(int((w + 1) / 2 +np.ceil(pen_width/2)), int(h / 2), int(w / 2) , h)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(27,90,128)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,0))))
        painter.drawRect(pen_width, int(h / 2), w, h)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(w * 1.25), 0, self.width(), w), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text().split(',')[0])
        
    def draw_unchecked(self, event, painter: QtGui.QPainter):
        w = self.height()
        h = int(self.height() / 2)
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,121,144)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,121,144))))
        painter.drawRect(0, int(h / 2), int(w / 2) , h)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(2,65,103)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,0))))
        painter.drawRect(int(pen_width/2), int(h / 2), w, h)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(w * 1.25), 0, self.width(), w), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text().split(',')[-1])
        
    def draw_hover_unchecked(self, event, painter: QtGui.QPainter):
        w = self.height()
        h = int(self.height() / 2)
        pen_width = int(scale*2)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(25,146,169)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(25,146,169))))
        painter.drawRect(int(np.ceil(pen_width/2)), int(h / 2), int(w / 2) , h)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(27,90,128)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,0))))
        painter.drawRect(pen_width, int(h / 2), w, h)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(w * 1.25), 0, self.width(), w), QtCore.Qt.AlignmentFlag.AlignLeft|QtCore.Qt.AlignmentFlag.AlignVCenter, self.text().split(',')[-1])

    def draw_disabled_overlay(self, event, painter: QtGui.QPainter):
        w = self.height()
        h = int(self.height() / 2)
        pen_width = int(scale*2)
        
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(150,150,150)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,120))))
        painter.drawRect(int(pen_width/2), int(h / 2), w, h)

        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255,120))))
        painter.drawRect(QtCore.QRect(int(w * 1.25), 0, self.width(), w))

class WGroupBox(QtWidgets.QGroupBox):
    mouse_enter = QtCore.Signal()
    mouse_leave = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        QtWidgets.QGroupBox.__init__(self, *args, **kwargs)

    def enterEvent(self, event: QtGui.QEnterEvent | None) -> None:
        self.mouse_enter.emit()
        return super().enterEvent(event)

    def leaveEvent(self, a0: QtCore.QEvent | None) -> None:
        self.mouse_leave.emit()
        return super().leaveEvent(a0)
    
    def paintEvent(self, a0: QtGui.QPaintEvent | None) -> None:
        painter = QtGui.QPainter()
        painter.begin(self)
        if self.isCheckable():
            if self.isChecked():
                if not self.underMouse():
                    self.draw_checked(a0, painter)
                else:
                    self.draw_hover_checked(a0, painter)
            else:
                if not self.underMouse():
                    self.draw_unchecked(a0, painter)
                else:
                    self.draw_hover_unchecked(a0, painter)
        else:
            self.draw_default(a0, painter)
        painter.end()

    def draw_default(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        titlerect = self.fontMetrics().boundingRect(self.title())
        htext = titlerect.height()
        pen_width = int(scale*2)

        # groupbox border
        if not self.isFlat():
            painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(217,217,217)), 1))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
            painter.drawRect(0, int(htext/2), w-1, h-int(htext/2)-1)

        # title with white background
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(htext/2), 0, int(titlerect.width() + htext), htext)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(htext/2), 0, int(titlerect.width() + htext), htext+2), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignTop, self.title())
        
    def draw_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        titlerect = self.fontMetrics().boundingRect(self.title())
        htext = titlerect.height()
        pen_width = int(scale*2)

        # groupbox border
        if not self.isFlat():
            painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(217,217,217)), 1))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
            painter.drawRect(0, int(htext/2), w-1, h-int(htext/2)-1)

        # title with white background
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(htext/2), 0, int(titlerect.width() + 2 * htext), htext)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(htext * 1.5), 0, titlerect.width() + htext, htext+2), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignTop, self.title())
        
        # indicator
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,71,54)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(29,121,104))))
        painter.drawRect(QtCore.QRectF(int(htext/1.2), pen_width, htext*0.9-2*pen_width, htext*0.9-2*pen_width))

    def draw_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        titlerect = self.fontMetrics().boundingRect(self.title())
        htext = titlerect.height()
        pen_width = int(scale*2)

        # groupbox border
        if not self.isFlat():
            painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(200,200,200)), 1))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
            painter.drawRect(QtCore.QRectF(0, int(htext/2), w-1, h-int(htext/2)-1))

        # title with white background
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(htext/2), 0, int(titlerect.width() + 2 * htext), htext)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(htext * 1.5), 0, titlerect.width() + htext, htext+2), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignTop, self.title())
        
        # indicator
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(150,0,0)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(200,50,50))))
        painter.drawRect(QtCore.QRectF(int(htext/1.2), pen_width, htext*0.9-2*pen_width, htext*0.9-2*pen_width))

    def draw_hover_checked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        titlerect = self.fontMetrics().boundingRect(self.title())
        htext = titlerect.height()
        pen_width = int(scale*2)

        # groupbox border
        if not self.isFlat():
            painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(200,200,200)), 1))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
            painter.drawRect(0, int(htext/2), w-1, h-int(htext/2)-1)

        # title with white background
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(htext/2), 0, int(titlerect.width() + 2 * htext), htext)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(htext * 1.5), 0, titlerect.width() + htext, htext+2), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignTop, self.title())
        
        # indicator
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(4,96,79)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(54,146,129))))
        painter.drawRect(QtCore.QRectF(int(htext/1.2)+1, pen_width, htext*0.9-2*pen_width, htext*0.9-2*pen_width))

    def draw_hover_unchecked(self, event, painter: QtGui.QPainter):
        w = self.width()
        h = self.height()
        titlerect = self.fontMetrics().boundingRect(self.title())
        htext = titlerect.height()
        pen_width = int(scale*2)

        # groupbox border
        if not self.isFlat():
            painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(200,200,200)), 1))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
            painter.drawRect(0, int(htext/2), w-1, h-int(htext/2)-1)

        # title with white background
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(255,255,255)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(255,255,255))))
        painter.drawRect(int(htext/2), 0, int(titlerect.width() + 2 * htext), htext)
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(0,0,0)), 1))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(0,0,0))))
        painter.drawText(QtCore.QRect(int(htext * 1.5), 0, titlerect.width() + htext, htext+2), QtCore.Qt.AlignmentFlag.AlignHCenter|QtCore.Qt.AlignmentFlag.AlignTop, self.title())
        
        # indicator
        painter.setPen(QtGui.QPen(QtGui.QBrush(QtGui.QColor(175,25,25)), pen_width, join=QtCore.Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(QtGui.QColor(225,75,75))))
        painter.drawRect(QtCore.QRectF(int(htext/1.2)+1, pen_width, htext*0.9-2*pen_width, htext*0.9-2*pen_width))


class WProgressBar(QtWidgets.QLabel):

    def __init__(self, *args, **kwargs):
        QtWidgets.QLabel.__init__(self, *args, **kwargs)

    def init(self):
        self.max_width = self.geometry().width()

    def set_progress(self, progress: float):
        '''
        progress is a float between 0 and 1.
        '''
        self.setGeometry(self.geometry().x(), self.geometry().y(), int(progress*self.max_width*scale), self.geometry().height())


# https://stackoverflow.com/questions/58056006/annotate-lines-of-a-plot-with-matplotlib-when-hover-with-mouse
class WFigureCanvas(FigureCanvasQTAgg):
    mouse_hover = QtCore.Signal()
    paint_event = QtCore.Signal()

    def __init__(self, figure, bar = False) -> None:
        super().__init__(figure)

        self.fig = figure

        # Create a figure with axes
        self.ax = self.figure.add_subplot(111)

        # Set up connectivity
        if bar :
            self.cid = self.mpl_connect("motion_notify_event", self.hover_histogram)
        else :
            self.cid = self.mpl_connect("motion_notify_event", self.hover)

        self.text = ""
        self.posx = 0.0
        self.posy = 0.0
        self.marker = None
        self.outline = None
        self.markerpos = None
        self.annot = self.ax.annotate(self.text, xy=(self.posx, self.posy), xycoords='data', textcoords='offset points', xytext=(5, 5))
        self.ax.grid(True, which="both", axis="both")
        self.use_mag = False
        self.annot.set_visible(False)
        self.setAcceptDrops(True)
        self.binsize = 0.0
        self.hover_bar = None
        self.y = []
        self.x = []
        self.interactive = True

    def Mag(self, value, sigNum):
        l = [" "," k"," M"," G"," T"]
        if (value > 1):
            magnitude = int(np.log10(value)/3)
            value /= 10**(magnitude*3)
            return str(round(value,sigNum)) + l[magnitude]
        else:
            return str(round(value,sigNum)) + " "
        
    def update_xy(self, x ,y):
        self.x = x
        self.y = y
        if len(x) > 1:
            self.binsize = x[1]-x[0]
        
    def update_annot(self, line, ind):
        x=line.get_xdata()
        y=line.get_ydata()
        c=line.get_color()
        self.posx, self.posy = [x[ind['ind'][0]], y[ind['ind'][0]]]
        if self.use_mag:
            self.text = f"{line.get_label()}\nx: {self.posx}\ny: {self.Mag(self.posy, 3)}"
        else:
            self.text = f"{line.get_label()}\nx: {self.posx}\ny: {self.posy}"
        self.annot = self.ax.annotate(self.text, xy=(self.posx, self.posy), xycoords='data', textcoords='offset points', xytext=(5, 5), fontsize=10*scale)
        if (self.posx, self.posy) != self.markerpos:
            if self.marker:
                self.marker.remove()
                del self.marker
            if self.outline:
                for l in self.outline:
                    l.remove()
                del self.outline
            self.outline = self.ax.plot(x, y, color=c, lw=2, path_effects=[pe.Stroke(linewidth=4, foreground='w'), pe.Normal()])
            self.marker = self.ax.scatter(self.posx, self.posy, edgecolor='w', linewidth=1, facecolor=c, zorder=100)
            self.markerpos = (self.posx, self.posy)
            self.ax.figure.canvas.draw_idle()


    def hover(self, event):
        if not self.interactive or not self.mouseMoveEvent: return
        vis = self.annot.get_visible()
        if event.inaxes == self.ax:
            self.annot.set_visible(False)
            try:
                if self.marker:
                    self.marker.remove()
                    del self.marker
            except AttributeError:
                pass
            try:
                if self.outline:
                    for l in self.outline:
                        l.remove()
                    del self.outline
            except (AttributeError, ValueError):
                pass
            self.marker = None
            self.outline = None
            self.markerpos = (0, 0)
            for line in self.ax.get_lines():
                cont, ind = line.contains(event)
                if cont:
                    self.update_annot(line, ind)
                    self.annot.set_visible(True)
                    self.draw_idle()
                    break
                else:
                    if vis:
                        self.text = ""
                        self.draw_idle()
        self.mouse_hover.emit()

    def hover_histogram(self, event):
        if not self.interactive or not self.mouseMoveEvent: return        
        vis = self.annot.get_visible()
        if event.inaxes == self.ax:
            self.annot.set_visible(False)
            if self.hover_bar:
                self.hover_bar.remove()
                del self.hover_bar
            self.hover_bar = None
            for x, y in zip(self.x, self.y):
                if (x <= event.xdata <= x+self.binsize) and (0 <= event.ydata <= y):
                    self.text = "X = " + str(round(x, 3)) + ", Count = " + str(int(y))
                    self.posx = self.ax.get_xlim()[0]
                    self.posy = self.ax.get_ylim()[1]*0.9
                    self.annot = self.ax.annotate(self.text, xy=(self.posx, self.posy), xycoords='data', textcoords='offset points', xytext=(5, 5), fontsize=10*scale)
                    self.annot.set_visible(True)
                    self.hover_bar = self.ax.add_artist(Rectangle((x,0), self.binsize, y, facecolor='#ffffff80'))
                    self.draw_idle()
                    break
                elif vis:
                        self.text = ""
                        self.draw_idle()
        self.mouse_hover.emit()

    def dragEnterEvent(self, a0: QtGui.QDragEnterEvent | None) -> None:
        if a0.mimeData().hasText():
            a0.accept()
        else:
            a0.ignore()
    
    def dropEvent(self, a0: QtGui.QDropEvent | None) -> None:
        data = pd.read_csv(a0.mimeData().text())
        if data.columns[0] == 'DAC':
            col_names = data.columns.values
            try:
                data = data.to_numpy()
                for l in self.ax.lines:
                    l.remove()
                self.ax.set_prop_cycle(None)
                for ch, label in zip(data[:, 1:].T, col_names[1:]):
                    self.ax.plot(data[:,0], ch, label=label)
                #self.ax.plot(data[:,0], data[:,1:])
                self.ax.figure.canvas.draw_idle()
            except Exception as e:
                print(e)
                return
        elif data.columns.values.tolist() == ['add', 'subadd', 'data']:
            try:
                data = pd.read_csv(a0.mimeData().text(), index_col=None, dtype={"add": int, "subadd": int, "data": str})
                self.parentWidget().window().i2c_drop_event.emit(data)
            except Exception as err:
                print(err)

        else:
            return
    
    def resizeEvent(self, event):
        self.resize_font()
        return super().resizeEvent(event)
    
    def resize_font(self):
        for item in ([self.ax.title, self.ax.xaxis.label, self.ax.yaxis.label] + self.ax.get_xticklabels() + self.ax.get_yticklabels()):
            item.set_fontsize(10*scale)      
    
    def paintEvent(self, event):
        self.paint_event.emit()
        return super().paintEvent(event)
        
        