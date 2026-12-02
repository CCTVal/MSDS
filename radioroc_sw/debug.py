import uiroc.device as device
import uiroc.i2c as i2c
from time import sleep
import numpy as np
import pyvisa
from qtpy import QtWidgets, QtCore
import uiroc.weedgets as weedgets
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from matplotlib.figure import Figure


def write_fpga(ui):
    add = int(ui.lineEdit_fpgaAdd.text())
    word = ui.lineEdit_writeFPGAword.text()
    device.write_word(add, word)

def read_fpga(ui):
    add = int(ui.lineEdit_fpgaAdd.text())
    ui.lineEdit_readFPGAword.setText(device.read_word(add))

def write_i2c(ui):
    add = int(ui.lineEdit_i2cadd.text())
    sub_add = int(ui.lineEdit_i2csubadd.text())
    data = ui.lineEdit_i2cdatawrite.text()
    i2c.write_register(add, sub_add, data)

def read_i2c(ui):
    add = int(ui.lineEdit_i2cadd.text())
    sub_add = int(ui.lineEdit_i2csubadd.text())
    res = i2c.read_register(add, sub_add)
    ui.lineEdit_i2cdataread.setText(res)
    
def scan_visa_devices(ui):
    rm = pyvisa.ResourceManager()
    lst = rm.list_resources()
    for inst in lst:
        ui.comboBox_visa_devices.addItem(inst)

def dmm_linearity(ui):
    rm = pyvisa.ResourceManager()
    instr_name = ui.comboBox_visa_devices.currentText()
    keithley = rm.open_resource(instr_name)
    keithley.write("*rst; status:preset; *cls")
    
    # create dac values vector
    min = 0
    max = 1023
    step = 8
    dac = np.arange(min, max, step, dtype=int)
    if not dac.__contains__(max):
        dac = np.append(dac, max)
    # create array to store results
    lin = np.empty((len(dac), 2))
    lin[:] = np.nan
    lin[:, 0] = dac[:]

    # delete previous plot
    if ui.widget_visa_plot.layout() is not None:
        for i in reversed(range(ui.widget_visa_plot.layout().count())):
            widget = ui.widget_visa_plot.layout().itemAt(i).widget()
            ui.widget_visa_plot.layout().removeWidget(widget)
            widget.setParent(None)

    # reinitialize canvas
    if ui.widget_visa_plot.layout() is not None:
        layout = ui.widget_visa_plot.layout()
    else:
        layout = QtWidgets.QVBoxLayout()

    canvas = weedgets.WFigureCanvas(Figure())

    canvas.mouse_hover.connect(lambda: ui.label_help.setText(canvas.text))

    layout.addWidget(canvas)
    layout.addWidget(NavigationToolbar2QT(canvas))
    ui.widget_visa_plot.setLayout(layout)

    for i, th in enumerate(dac):
        str_dac = '{0:010b}'.format(th)
        i2c.write_register(65, 2, "000000" + str_dac[0:2])
        i2c.write_register(65, 1, str_dac[2:])
        sleep(0.01)
        keithley.write("READ?")
        lin[i, 1] = keithley.read()

    canvas.figure.axes[0].plot(lin[:, 0], lin[:, 1])

# # class PandasModel from https://stackoverflow.com/questions/44603119/how-to-display-a-pandas-data-frame-with-pyqt5-pyside2
# class PandasModel(QtCore.QAbstractTableModel):

#     def __init__(self, data):
#         QtCore.QAbstractTableModel.__init__(self)
#         self._data = data

#     def rowCount(self, parent=None):
#         return self._data.shape[0]

#     def columnCount(self, parent=None):
#         return self._data.shape[1]

#     def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
#         if index.isValid():
#             if role == QtCore.Qt.ItemDataRole.DisplayRole:
#                 return str(self._data.iloc[index.row(), index.column()])
#         return None

#     def headerData(self, col, orientation, role):
#         if orientation == QtCore.Qt.Orientation.Horizontal and role == QtCore.Qt.ItemDataRole.DisplayRole:
#             return self._data.columns[col]
#         return None