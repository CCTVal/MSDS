import serial
import serial.tools.list_ports
import time
import threading
import pathlib
import uiroc.device as device
from uiroc.weedgets import WFigureCanvas
from matplotlib.pyplot import Figure
import numpy as np
from qtpy import QtCore, QtWidgets, QtGui

canvas_U = WFigureCanvas(Figure())
canvas_I = WFigureCanvas(Figure())
connected = False
serialPort = 0
a7585Timer = 0
Umonitor = [0]*100
Imonitor = [0]*100


def init(ui, window):
    ui.pushButton_a7585_connect.clicked.connect(lambda: connect(ui))
    ui.comboBox_a7585_mode.activated.connect(lambda: set_mode(ui))
    set_line_edit(ui.lineEdit_a7585_U, 20.0, 85.0, set_tension, [ui])
    set_line_edit(ui.lineEdit_a7585_I, 0.0, 100000.0, set_max_current, [ui])
    set_line_edit(ui.lineEdit_a7585_RS, 0.1, 10000.0, set_ramp_speed, [ui])
    set_line_edit(ui.lineEdit_temp_M2, 0.0, 100000.0, set_temp_M2, [ui])
    set_line_edit(ui.lineEdit_temp_M, 0.0, 100000.0, set_temp_M, [ui])
    set_line_edit(ui.lineEdit_temp_Q, 0.0, 100000.0, set_temp_Q, [ui])
    ui.checkBox_enHV.clicked.connect(lambda checked: set_enHV(ui, checked))
    ui.checkBox_enTC.clicked.connect(lambda checked: set_TC(ui, checked))
    ui.widget_led.setText("")
    ui.widget_led.lower()
    ui.pushButton_a7585_save.clicked.connect(lambda: save(ui, window))
    ui.pushButton_a7585_load.clicked.connect(lambda: load(ui, window))
    ui.pushButton_a7585_send.clicked.connect(lambda: send(ui))
    ui.label_targetU.setVisible(False)
    ui.init_canvas(canvas_U, ui.widget_a7585_umonitor, False)
    canvas_U.interactive = False
    canvas_U.ax.set_xlabel("Time (s)")
    canvas_U.ax.set_ylabel("Voltage (V)")
    ui.init_canvas(canvas_I, ui.widget_a7585_imonitor, False)
    canvas_I.interactive = False
    canvas_I.ax.set_xlabel("Time (s)")
    canvas_I.ax.set_ylabel("Current (µA)")
    ui.label_a7585_U.raise_()
    ui.label_a7585_I.raise_()
    canvas_U.figure.tight_layout(rect=[0.05,0.1,0.95,0.95])
    canvas_I.figure.tight_layout(rect=[0.05,0.1,0.95,0.95])

def connect(ui):
    global connected, serialPort, a7585Timer
    if not connected:
        ports = serial.tools.list_ports.comports()
        for port in ports:
            try:
                serialPort = serial.Serial(port=port.device, baudrate=115200, bytesize=8, parity='N', stopbits=1, timeout=1)
                set_machine_mode()
                set(0, 0)
                r = read_line_with_timeout(1000)
                if "OK" in r:
                    set(1, 0)
                    set(3, 10)
                    set(2, 20)
                    set(5, 1)
                    time.sleep(0.2)
                    ui.widget_led.set_state(0)
                    ui.widget_led.raise_()
                    ui.checkBox_enHV.setChecked(False)
                    ui.lineEdit_a7585_U.setText("20")
                    ui.lineEdit_a7585_I.setText("1000")
                    ui.lineEdit_a7585_RS.setText("10")
                    ui.lineEdit_a7585_U.setStyleSheet(ui.lineEdit_a7585_U.default_style)
                    ui.lineEdit_a7585_I.setStyleSheet(ui.lineEdit_a7585_I.default_style)
                    ui.lineEdit_a7585_RS.setStyleSheet(ui.lineEdit_a7585_RS.default_style) 
                    ui.lineEdit_a7585_U.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                    ui.lineEdit_a7585_I.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                    ui.lineEdit_a7585_RS.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft) 
                    ui.pushButton_a7585_connect.setText("Disconnect")
                    connected = True
                    read_all()
                    a7585Timer = threading.Timer(1, lambda: cb(ui))
                    a7585Timer.start()
                    break
                else :
                    serialPort.close()
            except Exception as ex:
                print(f"Error connecting to port {port}: {ex}")
        if not connected:
            print("Error", "Device A7585 could not be accessed")
    else:
        a7585Timer.cancel()
        a7585Timer = 0
        ui.checkBox_enHV.setChecked(False)
        set(0, 0)
        set(1, 0)
        set(3, 10)
        set(2, 20)
        set (5, 1)
        ui.label_a7585_U.setText("")
        ui.label_a7585_I.setText("")
        ui.label_targetU.setText("")
        ui.pushButton_a7585_connect.setText("Connect A7585")
        ui.widget_led.set_state(-1)
        ui.widget_led.lower()
        time.sleep(0.2)
        serialPort.close()
        serialPort = 0
        connected = False

mutex = threading.Lock()
def set_machine_mode():
    global serialPort
    with mutex: serialPort.write("AT+MACHINE\n\r".encode())

def set(add, val):
    global serialPort
    with mutex : serialPort.write(("AT+SET," + str(add) + "," + str(val) + "\n\r").encode())

def get(add):
    global serialPort
    with mutex: serialPort.write(("AT+GET," + str(add) + "\n\r").encode())

def read_all():
    global serialPort
    with mutex: r = serialPort.read_all()
    return r.decode()

def read_line_with_timeout(timeout_milliseconds):
    global serialPort
    line_read = False
    received_line = ""
    def read_from_serial():
        nonlocal line_read, received_line
        with mutex: received_line = serialPort.readline().decode()
        line_read = True
    serial_thread = threading.Thread(target=read_from_serial,daemon=True)
    serial_thread.start()
    serial_thread.join(timeout_milliseconds)
    if serial_thread.is_alive(): line_read = False
    if line_read: return received_line
    else: return ""

def cb(ui):
    global a7585Timer
    a7585Timer.cancel()
    if connected:
        watch = time.time()
        read_all()
        get(231)
        r = read_line_with_timeout(1000)
        if len(r) > 3:
            Umonitor[:-1] = Umonitor[1:]
            Umonitor[-1] = float(r[3:])
            ui.label_a7585_U.setText(f"{round(Umonitor[-1],3)} V")
            ui.widget_led.setText(f"{round(Umonitor[-1])}V")
        get(232)
        r = read_line_with_timeout(1000)
        if len(r) > 3 :
            try:
                Imonitor[:-1] = Imonitor[1:]
                Imonitor[-1] = float(r[3:])*1000
                ui.label_a7585_I.setText(f"{round(Imonitor[-1],3)} µA")
            except: None
        get(0)
        r = read_line_with_timeout(1000) 
        if "false" in r and ui.checkBox_enHV.isChecked(): 
            ui.label_a7585_I.setStyleSheet("QLabel{color: rgb(235,36,14);}")
            ui.widget_led.set_state(0)
            ui.checkBox_enHV.setChecked(False)
        plot(canvas_U, Umonitor, "tab:blue")
        plot(canvas_I, Imonitor, "tab:red")
        elapsed_time = time.time() - watch
        a7585Timer = threading.Timer(max(0, 1 - elapsed_time), lambda: cb(ui))
        a7585Timer.start()

def plot(cnv: WFigureCanvas, data, color):
        ax = cnv.ax
        for l in ax.lines:
            l.remove()
        ax.plot(data, color=color)
        ax.relim()
        ax.autoscale()
        cnv.draw_idle()
        cnv.flush_events()

def set_mode(ui):
    if serialPort == 0: return
    set(1, ui.comboBox_a7585_mode.currentIndex())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_tension(ui):
    if serialPort == 0: return
    set(2, ui.lineEdit_a7585_U.text())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_max_current(ui):
    if serialPort == 0: return
    set(5, float(ui.lineEdit_a7585_I.text())/1000)
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_temp_M2(ui):
    if serialPort == 0: return
    set(7, ui.lineEdit_temp_M2.text())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_temp_M(ui):
    if serialPort == 0: return
    set(8, ui.lineEdit_temp_M2.text())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_temp_Q(ui):
    if serialPort == 0: return
    set(9, ui.lineEdit_temp_M2.text())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_ramp_speed(ui):
    if serialPort == 0: return
    set(3, ui.lineEdit_a7585_RS.text())
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")

def set_enHV(ui, checked):
    if serialPort == 0:
        ui.checkBox_enHV.setChecked(False)
        ui.msgbox("Warning","Device A7585 not connected, command ignored. Connect the device before trying to Enable the HV.")
        return
    v = "1" if checked else "0"
    set(0, v)
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")
    if checked: 
        ui.widget_led.set_state(1)
    else: 
        ui.widget_led.set_state(0)

Tinit = 0
Vinit = 0
a7585Tcomp = 0
def set_TC(ui, checked):
    global Tinit, Vinit, a7585Tcomp
    if serialPort == 0 or device.dev is None: return
    if checked:
        try : temperature = (int(device.read_word(51), 2) * 256 + int(device.read_word(50), 2))/16
        except : temperature = 0
        if temperature >= 2048: temperature -= 1024
        temperature *= 0.0625
        Tinit = temperature
        Vinit = float(ui.lineEdit_a7585_U.text())
        ui.label_targetU.setVisible(True)
        ui.label_targetU.setText(ui.lineEdit_a7585_U.text())
        a7585Tcomp = threading.Timer(1, lambda: tc(ui))
        a7585Tcomp.start()
    else : 
        a7585Tcomp.cancel()
        ui.label_targetU.setVisible(False)

def tc(ui):
    slope = 0.02936; #V/°C
    if serialPort == 0: return
    watch = time.time()
    try : temperature = (int(device.read_word(51), 2) * 256 + int(device.read_word(50), 2))/16
    except : temperature = 0
    if temperature >= 2048: temperature -= 1024
    temperature *= 0.0625
    Tnew = temperature
    Vbias = Vinit + slope * (Tnew - Tinit)
    set(2, Vbias)
    ui.label_targetU.setText(str(Vbias))
    elapsed_time = time.time() - watch
    a7585Tcomp = threading.Timer(max(0, 1 - elapsed_time), lambda: tc(ui))
    a7585Tcomp.start()

def save(ui, window):
    global a7585Timer
    if serialPort == 0: return
    home_dir = str(pathlib.Path.home())
    filename = QtWidgets.QFileDialog.getSaveFileName(window, 'Save file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        a7585Timer.cancel()
        time.sleep(0.2)
        read_all()
        get(1)
        get(2)
        get(5)
        get(3)
        time.sleep(0.2)
        r = read_all()
        f = open(filename[0], 'w+')
        f.write(r)
        f.close()
        a7585Timer = threading.Timer(1, lambda: cb(ui))
        a7585Timer.start()

def load(ui, window):
    global a7585Timer
    if serialPort == 0: return
    home_dir = str(pathlib.Path.home())
    filename = QtWidgets.QFileDialog.getOpenFileName(window, 'Open file', home_dir, "CSV files (*.csv)")
    if filename[0]:
        a7585Timer.cancel()
        ui.checkBox_enHV.setChecked(False)
        ui.widget_led.set_state(0)
        ui.checkBox_enTC.setChecked(False)
        a7585Tcomp.cancel()
        ui.label_targetU.setVisible(False)
        ui.update()
        time.sleep(0.2)
        read_all()
        f = open(filename[0])
        lines = f.readlines()
        f.close()
        mode = "Digital" if lines[0][3:-1] == "0" else "Analog"
        ui.comboBox_a7585_mode.setCurrentText(mode)
        ui.lineEdit_a7585_U.setText(str(float(lines[2][3:])))
        ui.lineEdit_a7585_I.setText(str(float(lines[4][3:])*1000))
        ui.lineEdit_a7585_RS.setText(str(float(lines[6][3:])))
        ui.lineEdit_a7585_U.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft) 
        ui.lineEdit_a7585_I.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft) 
        ui.lineEdit_a7585_RS.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft) 
        set(0, 0)
        set(1, lines[0][3:])
        set(2, lines[2][3:])
        set(3, lines[6][3:])
        set(5, float(lines[4][3:])*1000)
        time.sleep(0.2)
        read_all()
        a7585Timer = threading.Timer(1, lambda: cb(ui))
        a7585Timer.start()
    
def send(ui):
    global a7585Timer
    if serialPort == 0: return
    ui.label_a7585_res.setText("")
    ui.label_a7585_res.repaint()
    a7585Timer.cancel()
    mode = (ui.comboBox_a7585_RW.currentIndex()==0)
    add = ui.lineEdit_a7585_add.text() 
    data = ui.lineEdit_a7585_data.text() 
    if mode: get(add)
    else: set(add, data)
    r = read_line_with_timeout(1000)
    if r == "": print("Timeout error")
    time.sleep(0.2)
    ui.label_a7585_res.setText(r)
    a7585Timer = threading.Timer(1, lambda: cb(ui))
    a7585Timer.start()
    
    
def set_line_edit(le, mn = 0, mx = 63, f = None, p = None):
    if type(mn) == int:
        le.setValidator(QtGui.QIntValidator(mn, mx))
    le.returnPressed.connect(lambda: f(*p))
    le.focus_out.connect(lambda: f(*p))
    le.setStyleSheet(le.default_style) 
    le.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)