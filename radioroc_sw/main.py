from radioroc2UI import *
import resources
import subprocess
import os
import sys
import debug
from keyboard import add_hotkey
from tempfile import gettempdir
import uiroc.device as device
import uiroc.i2c as i2c
import uiroc.weedgets as weedgets
import scurves, thresholdscan, adc, tdc, a7585, holdscan
import firmware_options as fo
import pandas as pd
from pathlib import Path
from qtpy import QtWidgets, QtCore
import threading
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT

full_screen_toggle = False
nostate_geom = QtCore.QRect(0, 0, 1280, 720)


class Radioroc2(Ui_MainWindow):

    def __init__(self, window: weedgets.WMainWindow):

        self.setupUi(window)

        add_hotkey("ctrl + d", lambda : self.stackedWidget_main.setCurrentIndex(0) if window.isActiveWindow() else False)

        # "data" is the argument from the i2c_drop_event signal and is passed to the i2c method.
        # The other argument is the ui to access and update the i2c widgets values
        window.i2c_drop_event.connect(lambda data:i2c.update_from_dataframe(data, self, no_write=self.thread_alive()))

        self.pushButton_tdcPage.setVisible(False)
        self.checkBox_enTC.setVisible(False)
        
        # top bar
        self.pushButton_fullscreen.clicked.connect(lambda: self.maximize_window(window))
        self.pushButton_minimized.clicked.connect(lambda: window.setWindowState(QtCore.Qt.WindowState.WindowMinimized))
        self.pushButton_closeapp.clicked.connect(self.close_app)
        self.pushButton_screenshot.clicked.connect(lambda: self.saveScreenshot(window))

        # menu tab
        self.pushButton_i2cPage.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(1))
        self.pushButton_i2cPage.clicked.connect(lambda: i2c.update_allwidget(self))
        self.pushButton_calibrationPage.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(2))
        self.pushButton_adcPage.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(3))
        self.pushButton_tdcPage.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(4))
        self.pushButton_fpgaPage.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(5))
        self.pushButton_a7585Page.clicked.connect(lambda: self.stackedWidget_main.setCurrentIndex(6))
        self.stackedWidget_main.setCurrentIndex(1)

        # i2c menu
        self.pushButton_i2cstandard.clicked.connect(lambda: self.stackedWidget_i2c.setCurrentIndex(0))
        self.pushButton_i2cregister.clicked.connect(lambda: self.stackedWidget_i2c.setCurrentIndex(1))
        self.stackedWidget_i2c.currentChanged.connect(lambda i: i2c.update_tabwidget(self) if i==0 else i2c.update_regwidget(self))

        # connect button
        self.pushButton_connect.clicked.connect(self.open_device)
        self.pushButton_connect.mouse_enter.connect(lambda: self.label_help.setText(self.pushButton_connect.property("help")))
        self.pushButton_connect.mouse_leave.connect(lambda: self.label_help.setText(""))
        self.comboBox_selDev.activated.connect(lambda: self.connect_device(self.comboBox_selDev.currentIndex()))

        # debug
        self.pushButton_write_fpga_register.clicked.connect(lambda: debug.write_fpga(self))
        self.pushButton_read_fpga_register.clicked.connect(lambda: debug.read_fpga(self))
        self.pushButton_write_i2c_register.clicked.connect(lambda: debug.write_i2c(self))
        self.pushButton_read_i2c_register.clicked.connect(lambda: debug.read_i2c(self))
        self.pushButton_scan_visa_device.clicked.connect(lambda: debug.scan_visa_devices(self))
        self.pushButton_start_dmm_linearity.clicked.connect(lambda: debug.dmm_linearity(self))
        
        # initialize properties in weedgets
        for weedget in self.centralwidget.findChildren((WComboBox, WLineEdit_int, WProgressBar)):
            weedget.init()

        for weedget in self.centralwidget.findChildren((WPushButton, WCheckBox, WSwitchBox_i2c, WLineEdit_int, WComboBox)):
            weedget.mouse_enter.connect(lambda w=weedget: self.label_help.setText(w.property("help")))
            weedget.mouse_leave.connect(lambda: self.label_help.setText(""))

        # create the i2c event connection in a loop because i2c functions are generic
        for weedget in self.tabWidget_i2c.findChildren(WLineEdit_i2c):
            weedget.returnPressed.connect(lambda w=weedget: i2c.set_value(weedget=w, ui=self, no_write=self.thread_alive()))
            weedget.focus_out.connect(lambda w=weedget: i2c.set_value(weedget=w, ui=self, no_write=self.thread_alive()))
            weedget.mouse_enter.connect(lambda w=weedget: self.label_help.setText(w.property("help")))
            weedget.mouse_leave.connect(lambda: self.label_help.setText(""))

        for weedget in self.tabWidget_i2c.findChildren((weedgets.WCheckBoxOn_i2c,WCheckBoxEn_i2c,WSwitchBox_i2c,WGroupBox)):
            weedget.clicked.connect(lambda state, w=weedget: i2c.set_value(weedget=w, state=state, ui=self, no_write=self.thread_alive()))
            weedget.mouse_enter.connect(lambda w=weedget: self.label_help.setText(w.property("help")))
            weedget.mouse_leave.connect(lambda: self.label_help.setText(""))

        for weedget in self.page_i2cregister.findChildren(WLineEdit_register):
            weedget.returnPressed.connect(lambda w=weedget: i2c.set_register_value(lineedit=w, ui=self, no_write=self.thread_alive()))
            weedget.mouse_enter.connect(lambda w=weedget: self.label_help.setText(w.property("help")))
            weedget.mouse_leave.connect(lambda: self.label_help.setText(""))

        for weedget in self.tabWidget_i2c.findChildren(WLineEdit_int):
            weedget.mouse_enter.connect(lambda w=weedget: self.label_help.setText(w.property("help")))
            weedget.mouse_leave.connect(lambda: self.label_help.setText(""))

        for btn in self.page_i2cregister.findChildren(QtWidgets.QPushButton):
            btn.clicked.connect(lambda state, w=btn: self.stacked_i2cregister(btn=w))

        # test input specific
        self.groupBox_intest.clicked.disconnect()
        self.groupBox_intest.clicked.connect(lambda state: self.test_input(state))
        self.lineEdit_intest.returnPressed.disconnect()
        self.lineEdit_intest.mouse_leave.disconnect()
        self.lineEdit_intest.returnPressed.connect(lambda: self.test_input(True))

        # miscellanous i2c tab widgets
        self.comboBox_seltrig.currentIndexChanged.connect(lambda: i2c.set_value(weedget=self.comboBox_seltrig, ui=self, no_write=self.thread_alive()))
        self.comboBox_seltrig.mouse_enter.connect(lambda: self.label_help.setText(self.comboBox_seltrig.property("help")))
        self.comboBox_seltrig.mouse_leave.connect(lambda: self.label_help.setText(""))

        self.pushButton_resetalli2c.clicked.connect(lambda: i2c.update_from_dataframe(pd.read_csv("radio_default_i2c.csv", index_col=None, dtype={"add": int, "subadd": int, "data": str}), self, no_write=self.thread_alive()))
        self.pushButton_readalli2c.clicked.connect(lambda: i2c.read_all(self) if not self.thread_alive() else print("Other operation is running, i2c read cancelled"))
        self.pushButton_writealli2c.clicked.connect(lambda: i2c.update_from_dataframe(i2c.df_i2c, self, no_write=self.thread_alive()))
        self.pushButton_savei2c.clicked.connect(lambda: i2c.save_file(window))
        self.pushButton_loadi2c.clicked.connect(lambda: i2c.load_file(self, window))

        self.lineEdit_chipID.returnPressed.connect(lambda: i2c.set_chipID(self.lineEdit_chipID))
        self.lineEdit_chipID.focus_out.connect(lambda: i2c.set_chipID(self.lineEdit_chipID))
        
        self.pushButton_allIndacOff.clicked.connect(lambda: self.set_all_checked(self.frame_inDac, False))
        self.pushButton_allIndacOn.clicked.connect(lambda: self.set_all_checked(self.frame_inDac))
        self.pushButton_maskAllT1.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskT1, False))
        self.pushButton_maskNoneT1.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskT1))
        self.pushButton_maskAllT2.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskT2, False))
        self.pushButton_maskNoneT2.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskT2))
        self.pushButton_maskAllTQ.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskTQ, False))
        self.pushButton_maskNoneTQ.clicked.connect(lambda: self.set_all_checked(self.groupBox_maskTQ))

        scurves.init(self, window)
        thresholdscan.init(self, window)
        holdscan.init(self, window)
        adc.init(self, window)
        tdc.init(self, window)
        fo.init(self)
        a7585.init(self, window)

        # probes
        for weedget in self.groupBox_analogprobe.findChildren(WCheckBox):
            weedget.clicked.connect(self.send_aprb)
        self.spinBox_anaprobe.valueChanged.connect(self.send_aprb)
        self.checkBox_dprbtq.stateChanged.connect(lambda state: self.spinBox_digprobe.setEnabled(state))
        for weedget in self.groupBox_digitalprobe.findChildren(WCheckBox):
            weedget.clicked.connect(self.send_dprb)
        self.spinBox_digprobe.valueChanged.connect(self.send_dprb)

        # update I²C config page with default values in file radio_default_i2c.csv
        if not Path("radio_default_i2c.csv").is_file():
            default_i2c = QtCore.QFile(":/files/radio_default_i2c.csv")
            if default_i2c.open(QtCore.QFile.OpenModeFlag.ReadOnly):
                with open("radio_default_i2c.csv", "wb") as file:
                    file.write(default_i2c.readAll().data())
            default_i2c.close()
        i2c.df_i2c = pd.read_csv("radio_default_i2c.csv", index_col=None, dtype={"add": int, "subadd": int, "data": str})
        i2c.update_allwidget(self)
        
        # store initial geometry for window scaling
        for widget in window.findChildren(QtWidgets.QWidget):
            widget.setProperty("initial_geometry", widget.geometry())
            widget.setProperty("initial_fontsize", widget.font().pointSizeF())

        # try connecting at start-up
        self.open_device()

    def thread_alive(self) -> bool:
        return scurves.thread_scurves.is_alive() or scurves.thread_scurves_auto.is_alive() or thresholdscan.thread_thresholdscan.is_alive() or holdscan.thread_holdscan.is_alive() or adc.thread_adc.is_alive()

    def close_app(self):
        if scurves.thread_scurves.is_alive():
            scurves.event_cancel_scurves.set()
            scurves.thread_scurves.join()
        if scurves.thread_scurves_auto.is_alive():
            scurves.event_cancel_scurves_auto.set()
            scurves.thread_scurves_auto.join()
        if thresholdscan.thread_thresholdscan.is_alive():
            thresholdscan.event_cancel_thresholdscan.set()
            thresholdscan.thread_thresholdscan.join()
        if holdscan.thread_holdscan.is_alive():
            holdscan.event_cancel_holdscan.set()
            holdscan.thread_holdscan.join()
        if adc.thread_adc.is_alive():
            adc.event_cancel_adc.set()
            adc.thread_adc.join()
        if a7585.connected:
            a7585.connect(self)
        sys.exit()

    def load_firmware(self):
        temp_path = gettempdir()
        temp_path = temp_path.replace("\\","/")  # windows OS only
        serialNumber = device.get_serial_number().decode()[:-1] + "B"
        mcsFile = QtCore.QFile(QtCore.QDirIterator(":/mcs").next())
        mcsFilename = f"{temp_path}/{mcsFile.fileName().split('/')[-1]}"
        fwloader = f"{temp_path}/fw_loader.exe"
        ftd2xx_net = f"{temp_path}/FTD2XX_NET.dll"

        if mcsFile.open(QtCore.QFile.OpenModeFlag.ReadOnly):
            with open(mcsFilename, "wb") as file:
                file.write(mcsFile.readAll().data())
        else:
            print("Error while reading mcs file")
            self.msgbox("Error","Error while reading mcs file")
            return
        mcsFile.close()

        fw_loader = QtCore.QFile(":/exe/fw_loader.exe")
        if fw_loader.open(QtCore.QFile.OpenModeFlag.ReadOnly):
            with open(fwloader, "wb") as file:
                file.write(fw_loader.readAll().data())
        else:
            print("Error while reading fw_loader.exe file")
            return
        fw_loader.close()
        
        ftdll = QtCore.QFile(":/dll/FTD2XX_NET.dll")
        if ftdll.open(QtCore.QFile.OpenModeFlag.ReadOnly):
            with open(ftd2xx_net, "wb") as file:
                file.write(ftdll.readAll().data())
        else:
            print("Error while reading FTD2XX_NET.dll file")
            return
        ftdll.close()

        subprocess.run([fwloader, mcsFilename, serialNumber])

        os.remove(fwloader)
        os.remove(ftd2xx_net)
        os.remove(mcsFilename)

    def saveScreenshot(self, window):
        screen = QtWidgets.QApplication.primaryScreen()
        screenshot = screen.grabWindow(ui.centralwidget.winId())
        home_dir = str(Path.home())
        filename = QtWidgets.QFileDialog.getSaveFileName(window, 'Save file', home_dir, "PNG files (*.png)")
        screenshot.save(filename[0], 'png')

    def me(self, event):
        self.cm.clear()
        action = self.cm.addAction("Save line carac")
        action.triggered.connect(lambda: tdc.save_carac(self.lineEdit_tdcToa))
    
    def show_cm(self, point):
        self.cm.exec(self.lineEdit_tdcToa.mapToGlobal(point))

    def init_canvas(self, canvas: weedgets.WFigureCanvas, widget: QtWidgets.QWidget, toolbar=True):
        layout = QtWidgets.QVBoxLayout()
        canvas.mouse_hover.connect(lambda: self.label_help.setText(canvas.text))
        layout.addWidget(canvas)
        if toolbar: layout.addWidget(NavigationToolbar2QT(canvas))
        widget.setLayout(layout)

    def maximize_window(self, window: weedgets.WMainWindow):
        global full_screen_toggle, nostate_geom
        if not full_screen_toggle:
            nostate_geom = window.geometry()
            window.setWindowState(QtCore.Qt.WindowState.WindowFullScreen)
            full_screen_toggle = True
        else:
            window.setWindowState(QtCore.Qt.WindowState.WindowNoState)
            window.setGeometry(nostate_geom)
            full_screen_toggle = False
        window.resize_window()
    
    def open_device(self):
        self.pushButton_connect.setEnabled(False)
        if device.get_status() != 0:
            device_list = device.get_device_list(b'RD')
            if len(device_list) > 1:
                self.comboBox_selDev.setGeometry(0, 0, 151, 22)
                self.comboBox_selDev.clear()
                self.comboBox_selDev.addItems(device_list)
            else :
                self.connect_device(0)
        else :
            self.connect_device(0)
    
    def connect_device(self, idx):
        self.comboBox_selDev.setGeometry(0, 0, 0, 0)
        thread_connect = threading.Thread(target=device.connect, args=(b'RD',idx, ))
        thread_connect.start()
        start_geom = self.pushButton_connect.geometry()
        end_geom = QtCore.QRect(int(start_geom.width()/2), 0, 0, start_geom.height())
        self.anim1 = QtCore.QPropertyAnimation(self.pushButton_connect, b'geometry')
        self.anim1.finished.connect(lambda: self.resume_connect(start_geom, thread_connect))
        self.anim1.setDuration(200)
        self.anim1.setStartValue(start_geom)
        self.anim1.setEndValue(end_geom)
        self.anim1.setEasingCurve(QtCore.QEasingCurve.Type.InCubic)
        self.anim1.start()

    def resume_connect(self, start_geom, thread_connect):
        end_geom = start_geom
        start_geom = self.pushButton_connect.geometry()
        self.anim2 = QtCore.QPropertyAnimation(self.pushButton_connect, b'geometry')
        self.anim2.setDuration(200)
        self.anim2.setStartValue(start_geom)
        self.anim2.setEndValue(end_geom)
        self.anim2.setEasingCurve(QtCore.QEasingCurve.Type.OutBounce)
        self.anim2.finished.connect(self.end_connect)

        self.centralwidget.repaint()
        thread_connect.join()
        self.anim2.start()
        self.pushButton_connect.setProperty("status", device.connect_status)
        self.pushButton_connect.setProperty("help", device.status_message)
        self.label_help.setText(device.status_message)

        if device.connect_status != 0: return
        expected_fw_version = int(self.label_topbar.text().split(".")[-1])
        if device.fw_version != int(self.label_topbar.text().split(".")[-1]):
            msgBox = QtWidgets.QMessageBox()
            msgBox.setWindowTitle("Firmware update needed")
            msgBox.setText(f"This board is using a firmware that doesn't correspond to the expected version. This board firmware version is {device.fw_version} and the expected version is {expected_fw_version}. Do you want to update firmware now ?")
            msgBox.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes|QtWidgets.QMessageBox.StandardButton.No)
            res = msgBox.exec()
            if res == QtWidgets.QMessageBox.StandardButton.Yes:
                self.load_firmware()

        thread_i2c = threading.Thread(target=self.write_read_verify_i2c)
        thread_i2c.start()

        # Start temperature measurement
        # device.write_word(49, "00110100")
        # device.write_word(48, "00000011")
        # device.write_word(48, "00000010")
        # a7585Timer = threading.Timer(1, lambda: fo.temperature_callback(ui))
        # a7585Timer.start()

        fo.set_io(ui)

    def end_connect(self):
        # reset geometry if animation bugs out
        if device.connect_status == 0: fo.set_io(self)
        g = self.pushButton_connect.geometry()
        self.pushButton_connect.setGeometry(QtCore.QRect(0, 0, g.height(), g.height()))
        self.pushButton_connect.setEnabled(True)

    def write_read_verify_i2c(self):
        i2c.write_fifo(i2c.df_i2c)
        data_read = i2c.read_fifo(i2c.df_i2c)
        i2c.verify_data(data_read, i2c.df_i2c)

    def send_aprb(self):
        reg = f"xxxx{int(self.checkBox_aprbshhg.isChecked())}{int(self.checkBox_aprbshlg.isChecked())}{int(self.checkBox_aprbpahg.isChecked())}{int(self.checkBox_aprbpalg.isChecked())}"
        df_temp = i2c.df_i2c[(i2c.df_i2c["add"] < 64) & (i2c.df_i2c["subadd"] == 66)]
        for ch in range(64):
            df_temp.iloc[ch, 2] = "xxxx0000"

        ch = int(self.spinBox_anaprobe.text())
        df_temp.iloc[ch, 2] = reg
        i2c.update_from_dataframe(df_temp, no_write=self.thread_alive())

    def send_dprb(self):
        reg = f"000000{int(self.checkBox_dprbglobaltrigger.isChecked())}{int(self.checkBox_dprbhold.isChecked())}"
        df_temp = i2c.df_i2c[(i2c.df_i2c["add"] == 65) & (i2c.df_i2c["subadd"] == 66)]
        df_temp.iloc[0, 2] = reg
        i2c.update_from_dataframe(df_temp)
        
        reg = f"xxx{int(self.checkBox_dprbtq.isChecked())}xxxx"
        df_temp = i2c.df_i2c[(i2c.df_i2c["add"] < 64) & (i2c.df_i2c["subadd"] == 66)]
        for ch in range(64):
            df_temp.iloc[ch, 2] = "xxx0xxxx"

        ch = int(self.spinBox_digprobe.text())
        df_temp.iloc[ch, 2] = reg
        i2c.update_from_dataframe(df_temp, no_write=self.thread_alive())

    def test_input(self, state):
        df_temp = i2c.df_i2c[(i2c.df_i2c["add"] < 64) & (i2c.df_i2c["subadd"] == 7)]
        for ch in range(64):
            df_temp.iloc[ch, 2] = "xxx0xxxx"
        if state:
            df_temp.iloc[int(self.lineEdit_intest.text()), 2] = "xxx1xxxx"
        i2c.update_from_dataframe(df_temp, no_write=self.thread_alive())
        self.lineEdit_intest.setStyleSheet(self.lineEdit_intest.default_style)
        self.lineEdit_intest.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
    
    def stacked_i2cregister(self, btn: QtWidgets.QPushButton):
        if (btn.geometry().topRight() == self.stackedWidget_i2cregisters.geometry().topLeft()) & (btn.geometry().y() == self.stackedWidget_i2cregisters.geometry().y()):
            self.stackedWidget_i2cregisters.setGeometry(0, 0, 0, 0)
        else:
            self.stackedWidget_i2cregisters.setGeometry(btn.geometry().topRight().x(), btn.geometry().topRight().y(), int(661 * weedgets.scale), int(281 * weedgets.scale))
            self.stackedWidget_i2cregisters.setCurrentIndex(int(btn.objectName()[-1]))

    def set_savepath(self, window, line_edit_savepath):
        home_dir = str(Path.home())
        filename = QtWidgets.QFileDialog.getSaveFileName(window, 'Save file', home_dir, "CSV files (*.csv)")
        if filename[0]:
            line_edit_savepath.setText(filename[0])
    
    def get_filepath(self, window):
        home_dir = str(Path.home())
        filename = QtWidgets.QFileDialog.getOpenFileName(window, 'Open file', home_dir, "TXT files (*.txt)")
        if filename[0]:
            return filename[0]
        return ""
    
    def set_savepathdir(self, line_edit_savepath):
        pathname = str(QtWidgets.QFileDialog.getExistingDirectory())
        if pathname:
            line_edit_savepath.setText(pathname)

    def slide_groupbox(self, btn: weedgets.WPushButton, gp: QtWidgets.QGroupBox, mouse_event: bool, nbpix):
        if mouse_event and btn.isChecked(): # don't slide if already showing
            return
        
        start_geom = gp.geometry()
        self.anim = QtCore.QPropertyAnimation(gp, b'geometry')
        self.anim.setDuration(200)
        self.anim.setStartValue(start_geom)

        if not mouse_event:
            if btn.isChecked():
                self.anim.setEndValue(QtCore.QRect(start_geom.x(), start_geom.y(), start_geom.width(), int(weedgets.scale * nbpix)))
            else:
                self.anim.setEndValue(QtCore.QRect(start_geom.x(), start_geom.y(), start_geom.width(), int(weedgets.scale * 0)))
            self.anim.start()
        else:
            self.anim.setEndValue(QtCore.QRect(start_geom.x(), start_geom.y(), start_geom.width(), int(weedgets.scale * nbpix)))
            self.anim.start()

    def set_all_checked(self, parent_container:QtWidgets.QWidget, checked=True):
        i2c_check = self.stackedWidget_main.currentIndex() == 1
        for w in parent_container.findChildren(QtWidgets.QWidget):
            if isinstance(w, QtWidgets.QAbstractButton):
                if w.isCheckable():
                    w.setChecked(checked)
                    if i2c_check:
                        i2c.set_value(w, checked, no_write=self.thread_alive())
        if i2c_check:
            i2c.update_tabwidget(self)
    
    def set_button_start(self, thread, button, text="start"):
        thread.join()
        button.setText(text)
        i2c.update_from_dataframe(i2c.df_i2c)

    def msgbox(self, title:str, message:str):
        msgBox = QtWidgets.QMessageBox()
        msgBox.setWindowTitle(title)
        msgBox.setText(message)
        res = msgBox.exec()
        return res

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)

    pixmap = QtGui.QPixmap(":/images/radioroc_splash.png")
    pixmap = pixmap.scaled(720, 720, QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation)
    splash = QtWidgets.QSplashScreen(pixmap)
    splash.show()
    app.processEvents()
    
    MainWindow = weedgets.WMainWindow()
    ui = Radioroc2(MainWindow)
    MainWindow.show()

    splash.finish(MainWindow)

    app.exec()
