import numpy as np
import pandas as pd
import uiroc.device as device
import uiroc.i2c as i2c
from time import sleep, perf_counter
from tempfile import gettempdir
import threading
from qtpy.QtWidgets import QPushButton
from uiroc.weedgets import WFigureCanvas
from matplotlib.figure import Figure

nb_channels = 64
thread_thresholdscan = threading.Thread()
thresholdscan_data_array = np.array
event_cancel_thresholdscan = threading.Event()
canvas_thresholdscan = WFigureCanvas(Figure())


def init(ui, window):
        # get temp directory path for default data save path
        temp_path = gettempdir()
        temp_path = temp_path.replace("\\","/")  # windows OS only

        ui.lineEdit_thresholdscansavepath.setText(temp_path + "/thresholdscan.csv")
        ui.pushButton_start_thresholdscan.clicked.connect(lambda: start(ui))
        ui.pushButton_thresholdscansavepath.clicked.connect(lambda: ui.set_savepath(window, ui.lineEdit_thresholdscansavepath))
        ui.pushButton_setignorethresholdscan.clicked.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorethresholdscan, ui.groupBox_setignorethresholdscan, False, 240))
        ui.pushButton_setignorethresholdscan.mouse_enter.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorethresholdscan, ui.groupBox_setignorethresholdscan, True, 20))
        ui.pushButton_setignorethresholdscan.mouse_leave.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorethresholdscan, ui.groupBox_setignorethresholdscan, True, 0))
        ui.pushButton_ignoreallthresholdscan.clicked.connect(lambda: ui.set_all_checked(ui.groupBox_setignorethresholdscan, False))
        ui.pushButton_plotallthresholdscan.clicked.connect(lambda: ui.set_all_checked(ui.groupBox_setignorethresholdscan))
        
        ui.init_canvas(canvas_thresholdscan, ui.widget_thresholdscanplot)
        canvas_thresholdscan.figure.axes[0].set_yscale("symlog")
        canvas_thresholdscan.use_mag = True
        canvas_thresholdscan.ax.set_xlabel("Threshold (DACu, 1 DACu = 250 µV)")
        canvas_thresholdscan.ax.set_ylabel("Trigger frequency (Hz)")
        
def start(ui):
    global thread_thresholdscan

    ui.pushButton_start_thresholdscan.setEnabled(False)
    
    # check board connection
    if device.read_word(100) == "00000000":
        ui.pushButton_start_thresholdscan.setEnabled(True)
        ui.msgbox("Error","No device connected!")
        return

    # check if already running
    if thread_thresholdscan.is_alive():
        ui.pushButton_start_thresholdscan.setEnabled(False)
        event_cancel_thresholdscan.set()
        thread_thresholdscan.join()
        ui.pushButton_start_thresholdscan.setEnabled(True)
        return
    
    # check if another thread is running
    if ui.thread_alive():
        print("Another measurement is currently running, threshold scan aborted.")
        return

    # get min, max and step
    min = int(ui.lineEdit_thresholdscanmin.text())
    max = int(ui.lineEdit_thresholdscanmax.text())
    step = int(ui.lineEdit_thresholdscanstep.text())
    if min < 0: min = 0
    if max > 1023: max = 1023
    if min > max:
        min = int(ui.lineEdit_scurvesmax.text())
        max = int(ui.lineEdit_scurvesmin.text())
    if step > (max - min): step = max - min
    if step == 0: step = 1
    
    ui.lineEdit_thresholdscanmin.setText(str(min))
    ui.lineEdit_thresholdscanmax.setText(str(max))
    ui.lineEdit_thresholdscanstep.setText(str(step))

    # create dac values vector
    dac = np.arange(min, max+step, step, dtype=int) if step > 0 else np.arange(max, min-step, step, dtype=int)

    # create bool array for ignored channels
    plot_channel = [True] * 64
    for pb in ui.groupBox_setignorethresholdscan.findChildren(QPushButton):
        ch = ''.join(x for x in pb.objectName() if x.isdigit())
        if ch != "":
            plot_channel[int(ch)] = pb.isChecked()

    if not plot_channel.__contains__(True):
        return

    ui.pushButton_start_thresholdscan.setText("stop")
    trigger_window_ms = int(ui.comboBox_timewdw.currentText())

    use_mask = ui.checkBox_maskthresholdscan.isChecked()
    use_ctest = ui.checkBox_ctestthscan.isChecked()
    T1_T2b = not ui.checkBox_T1T2b_thscan.isChecked()

    clps_T = "00010000" if T1_T2b else "00100000"
    for i in range(64):
        i2c.write_register(66,i,clps_T)

    thread_thresholdscan = threading.Thread(target=run, daemon=True, args=(dac, T1_T2b, use_mask, use_ctest, trigger_window_ms, plot_channel, ui.lineEdit_thresholdscansavepath.text(),))
    thread_thresholdscan.start()
    
    threading.Thread(target=ui.set_button_start, args=(thread_thresholdscan, ui.pushButton_start_thresholdscan), daemon=True).start()
    ui.pushButton_start_thresholdscan.repaint()
    sleep(0.5)
    ui.pushButton_start_thresholdscan.setEnabled(True)

def run(dac, T1_T2b, use_mask, use_ctest, trigger_window_ms, plot_channel, savefilename):
    global thresholdscan_data_array, event_cancel_thresholdscan

    # create array to store results
    thresholdscan_data_array = np.empty((len(dac), nb_channels + 1))
    thresholdscan_data_array[:] = np.nan
    thresholdscan_data_array[:, 0] = dac[:]

    # create dataframe to save thresholdscan to csv file
    col_names = [''] * (nb_channels + 1)
    col_names[0] = "DAC"
    for c in range(nb_channels):
        col_names[c + 1] = "ch" + str(c)
    df_out = pd.DataFrame(thresholdscan_data_array, columns=col_names)

    # start thread for plot update
    threading.Thread(target=update_plot, args=(col_names,)).start()

    # create an i2c dataframe for channel trigger masking
    df_mask = i2c.df_i2c[(i2c.df_i2c["add"] < nb_channels) & (i2c.df_i2c["subadd"] == 6)]
    df_ctest = i2c.df_i2c[(i2c.df_i2c["add"] < nb_channels) & (i2c.df_i2c["subadd"] == 7)]
    if use_mask:
        for ch in range(nb_channels):
            temp = list(df_mask.iloc[ch, 2])
            if T1_T2b: temp[3] = '0'
            else: temp[4] = '0'
            df_mask.iloc[ch, 2] = "".join(temp)
    if use_ctest:
        for ch in range(nb_channels):
            temp = list(df_ctest.iloc[ch, 2])
            temp[3] = '0'
            df_ctest.iloc[ch, 2] = "".join(temp)
    
    i2c.write_fifo(df_mask)
    w1 = device.read_word(1)
    start_time = perf_counter()

    reg65_2 = i2c.read_register(65,2)
    reg65_3 = i2c.read_register(65,3)
    
    for i in range(len(dac)):
        # set threshold value
        str_dac = '{0:010b}'.format(dac[i])
        if T1_T2b:
            i2c.write_register(65, 2, reg65_2[:-2] + str_dac[0:2])
            i2c.write_register(65, 1, str_dac[2:])
        else:
            i2c.write_register(65, 2, str_dac[4:] + reg65_2[-2:])
            i2c.write_register(65, 3, reg65_3[:4] + str_dac[:4])

        for ch in range(nb_channels):
            # check if user cancelled thresholdscan
            if event_cancel_thresholdscan.is_set():
                print("thresholdscan cancelled")
                df_out.to_csv(savefilename, index=False)
                stop_time = perf_counter()
                total_time = stop_time - start_time
                print(f"thresholdscan measurement time: {round(total_time, 3)} seconds")
                event_cancel_thresholdscan.clear()
                return
            
            if not plot_channel[ch]:
                continue

            # channel selection
            str_ch = '{0:08b}'.format(ch)
            device.write_word(6, str_ch)

            if use_mask:
                # unmask measured channel
                d = df_mask.iloc[ch]
                data = list(d["data"])
                if T1_T2b: data[3] = '1'
                else: data[4] = '1'
                i2c.write_register(int(d["add"]), int(d["subadd"]), "".join(data))
            if use_ctest:
                d = df_ctest.iloc[ch]
                data = list(d["data"])
                data[3] = '1'
                i2c.write_register(int(d["add"]), int(d["subadd"]), "".join(data))
            
            device.write_word(1, "01" + w1[2:8])    # reset + disable
            device.write_word(1, "00" + w1[2:8])    # stop reset
            device.write_word(1, "10" + w1[2:8])    # enable
            accurate_delay(trigger_window_ms)       # trigger counting window
            device.write_word(1, "00" + w1[2:8])    # disable

            if use_mask:
                # mask measured channel before moving to next channel
                d = df_mask.iloc[ch]
                data = list(d["data"])
                if T1_T2b: data[3] = '0'
                else: data[4] = '0'
                i2c.write_register(int(d["add"]), int(d["subadd"]), "".join(data))
            if use_ctest:
                d = df_ctest.iloc[ch]
                data = list(d["data"])
                data[3] = '0'
                i2c.write_register(int(d["add"]), int(d["subadd"]), "".join(data))
                
            # read measurements results
            trigger_count = device.read_words(96, 4)  # reads fifo 96 to 99 in a single usb call
            thresholdscan_data_array[i, ch + 1] = int.from_bytes(trigger_count, 'little') / (trigger_window_ms / 1000)

    df_out.to_csv(savefilename, index=False)
    stop_time = perf_counter()
    total_time = stop_time - start_time
    print(f"thresholdscan measurement time: {round(total_time, 3)} seconds")
    # reload intial i2c
    i2c.write_fifo(i2c.df_i2c)

def update_plot(col_names):
    global thresholdscan_data_array, thread_thresholdscan, canvas_thresholdscan
    ax = canvas_thresholdscan.figure.axes[0]
    canvas_thresholdscan.interactive = False
    while thread_thresholdscan.is_alive():
        sleep(0.5)
        for l in ax.lines:
            l.remove()
        ax.set_prop_cycle(None)
        dac = thresholdscan_data_array[:, 0]
        for ch, label in zip(thresholdscan_data_array[:, 1:].T, col_names[1:]):
            ax.plot(dac, ch, label=label)
        canvas_thresholdscan.draw_idle()
        canvas_thresholdscan.flush_events()

    for l in ax.lines:
        l.remove()
    ax.set_prop_cycle(None)
    dac = thresholdscan_data_array[:, 0]
    for ch, label in zip(thresholdscan_data_array[:, 1:].T, col_names[1:]):
        ax.plot(dac, ch, label=label)
    canvas_thresholdscan.draw_idle()
    canvas_thresholdscan.flush_events()
    canvas_thresholdscan.interactive = True

def accurate_delay(delay_ms):
    t = perf_counter() + delay_ms/1000
    while perf_counter() < t:
        pass
