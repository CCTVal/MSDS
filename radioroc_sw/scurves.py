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

from scipy.special import erfc
import scipy.optimize as opt

nb_channels = 64
thread_scurves = threading.Thread()
event_cancel_scurves = threading.Event()
thread_scurves_auto = threading.Thread()
event_cancel_scurves_auto = threading.Event()
scurves_data_array = np.array([])
canvas_scurves = WFigureCanvas(Figure())


def init(ui, window):
    # get temp directory path for default data save path
    temp_path = gettempdir()
    temp_path = temp_path.replace("\\","/")  # windows OS only

    ui.lineEdit_scurvessavepath.setText(temp_path + "/scurves.csv")
    ui.pushButton_start_scurves.clicked.connect(lambda: start(ui))
    ui.pushButton_scurvessavepath.clicked.connect(lambda: ui.set_savepath(window, ui.lineEdit_scurvessavepath))
    ui.pushButton_setignorescurves.clicked.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorescurves, ui.groupBox_setignorescurves, False, 240))
    ui.pushButton_setignorescurves.mouse_enter.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorescurves, ui.groupBox_setignorescurves, True, 20))
    ui.pushButton_setignorescurves.mouse_leave.connect(lambda: ui.slide_groupbox(ui.pushButton_setignorescurves, ui.groupBox_setignorescurves, True, 0))
    ui.pushButton_ignoreallscurves.clicked.connect(lambda: ui.set_all_checked(ui.groupBox_setignorescurves, False))
    ui.pushButton_plotallscurves.clicked.connect(lambda: ui.set_all_checked(ui.groupBox_setignorescurves))
    ui.pushButton_start_scurves_auto.clicked.connect(lambda: start_autocalibration(ui))
    
    ui.init_canvas(canvas_scurves, ui.widget_scurvesplot)
    canvas_scurves.ax.set_xlabel("Threshold (DACu, 1 DACu = 250 µV)")
    canvas_scurves.ax.set_ylabel("Trigger efficiency (%)")

def start(ui):
    global thread_scurves, event_cancel_scurves
    ui.pushButton_start_scurves.setEnabled(False)

    # check board connection
    if device.read_word(100) == "00000000":
        ui.pushButton_start_scurves.setEnabled(True)
        ui.msgbox("Error","No device connected!")
        return

    # check if already running
    if thread_scurves.is_alive():
        event_cancel_scurves.set()
        thread_scurves.join()
        ui.pushButton_start_scurves.setEnabled(True)
        return

    # check if another thread is running
    if ui.thread_alive():
        print("Another measurement is currently running, S-curves aborted.")
        return

    # get min, max and step
    min = int(ui.lineEdit_scurvesmin.text())
    max = int(ui.lineEdit_scurvesmax.text())
    step = int(ui.lineEdit_scurvesstep.text())
    if min < 0: min = 0
    if max > 1023: max = 1023
    if min > max:
        min = int(ui.lineEdit_scurvesmax.text())
        max = int(ui.lineEdit_scurvesmin.text())
    if step > (max - min): step = max - min
    if step == 0: step = 1

    ui.lineEdit_scurvesmin.setText(str(min))
    ui.lineEdit_scurvesmax.setText(str(max))
    ui.lineEdit_scurvesstep.setText(str(step))

    # create dac values vector
    if step > 0:
        dac = np.arange(min, max+step, step, dtype=int)
    else:
        dac = np.arange(max, min-step, step, dtype=int)

    # create bool array for ignored channels
    plot_channel = [True] * 64
    for pb in ui.groupBox_setignorescurves.findChildren(QPushButton):
        ch = ''.join(x for x in pb.objectName() if x.isdigit())
        if ch != "":
            plot_channel[int(ch)] = pb.isChecked()

    if not plot_channel.__contains__(True):
        return

    ui.pushButton_start_scurves.setText("stop")

    # clk speed
    w1 = device.read_word(1)
    clk_speed = ui.comboBox_scurvesClock.currentIndex()
    device.write_word(1, w1[0:4] + format(clk_speed, "02b") + w1[6:])

    # S-curves on level (0) or edge (1)
    w3 = device.read_word(3)
    device.write_word(3, w3[:-1] + str(int(ui.checkBox_edgeOrLevel.isChecked())))
    
    use_mask = ui.checkBox_maskscurves.isChecked()
    use_ctest = ui.checkBox_ctestscurves.isChecked()
    T1_T2b = not ui.checkBox_T1T2b.isChecked()

    clps_T = "00010000" if T1_T2b else "00100000"
    for i in range(64):
        i2c.write_register(66,i,clps_T)
    
    canvas_scurves.ax.clear()
    canvas_scurves.resize_font()
    canvas_scurves.ax.grid(True, which="both", axis="both")
    canvas_scurves.ax.set_xlabel("Threshold (DACu, 1 DACu = 250 µV)")
    canvas_scurves.ax.set_ylabel("Trigger efficiency (%)")

    thread_scurves = threading.Thread(target=run, daemon=True, args=(dac, T1_T2b, use_mask, use_ctest, clk_speed, plot_channel, ui.lineEdit_scurvessavepath.text(),))
    thread_scurves.start()
    
    threading.Thread(target=ui.set_button_start, args=(thread_scurves, ui.pushButton_start_scurves), daemon=True).start()
    ui.pushButton_start_scurves.repaint()
    sleep(0.5)
    ui.pushButton_start_scurves.setEnabled(True)

    # start thread for plot update
    col_names = [''] * (nb_channels + 1)
    col_names[0] = "DAC"
    for c in range(nb_channels):
        col_names[c + 1] = "ch" + str(c)
    threading.Thread(target=update_plot, args=(col_names,)).start()

def run(dac, T1_T2b, use_mask, use_ctest, clk_speed, plot_channel, savefilename):
    global scurves_data_array, event_cancel_scurves

    # create array to store results
    scurves_data_array = np.empty((len(dac), nb_channels + 1))
    scurves_data_array[:] = np.nan
    scurves_data_array[:, 0] = dac[:]

    # create dataframe to save staircase to csv file
    col_names = [''] * (nb_channels + 1)
    col_names[0] = "DAC"
    for c in range(nb_channels):
        col_names[c + 1] = "ch" + str(c)
    df_out = pd.DataFrame(scurves_data_array, columns=col_names)

    # create an i2c dataframe for channel trigger masking
    df_mask = i2c.df_i2c[(i2c.df_i2c["add"] < nb_channels) & (i2c.df_i2c["subadd"] == 6)]
    df_ctest = i2c.df_i2c[(i2c.df_i2c["add"] < nb_channels) & (i2c.df_i2c["subadd"] == 7)]
    if use_mask:
        for ch in range(nb_channels):
            temp = list(df_mask.iloc[ch, 2])
            if T1_T2b:
                temp[3] = '0'
            else:
                temp[4] = '0'
            df_mask.iloc[ch, 2] = "".join(temp)
    if use_ctest:
        for ch in range(nb_channels):
            temp = list(df_ctest.iloc[ch, 2])
            temp[3] = '0'
            df_ctest.iloc[ch, 2] = "".join(temp)

    i2c.write_fifo(df_mask)
    w1 = device.read_word(1)
    start_time = perf_counter()
    for i in range(len(dac)):
        # set threshold value
        str_dac = '{0:010b}'.format(dac[i])
        if T1_T2b:
            i2c.write_register(65, 2, "000000" + str_dac[0:2])
            i2c.write_register(65, 1, str_dac[2:])
        else:
            i2c.write_register(65, 2, str_dac[4:] + "00")
            i2c.write_register(65, 3, "0000" + str_dac[:4])
        # print(f"dac{'T1' if T1_T2b else 'T2'}: {dac[i]}")
        accurate_delay(1)

        for ch in range(nb_channels):
            # check if user cancelled s-curves
            if event_cancel_scurves.is_set():
                event_cancel_scurves.clear()
                print("s-curves cancelled")
                df_out.to_csv(savefilename, index=False)
                stop_time = perf_counter()
                total_time = stop_time - start_time
                print(f"s-curves measurement time: {round(total_time, 3)} seconds")
                device.write_word(1, w1[0:6] + "00") # rst and disable s-curves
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

            device.write_word(1, w1[0:6] + "00")    # reset + disable
            device.write_word(1, w1[0:6] + "10")    # stop reset
            device.write_word(1, w1[0:6] + "11")    # enable
            accurate_delay(220/10**(clk_speed))     # delay should be clk period 1/clk_speed times 200 clock counts. we add a little bit more time to be sure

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
            fifo8, fifo9 = device.read_words(8, 2)  # reads fifo 8 and 9 in a single usb call
            #fifo18, fifo19 = device.read_words(18, 2) # only when clock counts > 200.
            #pulse_data = fifo18 * 256 + fifo8
            #scurve_data = fifo19 * 256 + fifo9
            pulse_data = fifo8
            scurve_data = fifo9 if fifo9 < 200 else 200

            if pulse_data < 200 or scurve_data > 200:
                print(f"pulse data: {pulse_data}")
            else:
                scurves_data_array[i, ch + 1] = round(scurve_data * 100.0 / pulse_data, 1)
                
            device.write_word(1, w1[0:6] + "10")    # disable

    df_out.to_csv(savefilename, index=False)
    stop_time = perf_counter()
    total_time = stop_time - start_time
    print(f"s-curves measurement time: {round(total_time, 3)} seconds")
    
def update_plot(col_names):
    global canvas_scurves, scurves_data_array, thread_scurves, thread_scurves_auto
    ax = canvas_scurves.figure.axes[0]
    canvas_scurves.interactive = False
    while thread_scurves.is_alive() or thread_scurves_auto.is_alive():
        sleep(0.5)
        for l in ax.lines:
            l.remove()
        ax.set_prop_cycle(None)
        dac=scurves_data_array[:, 0]
        for ch, label in zip(scurves_data_array[:, 1:].T, col_names[1:]):
            ax.plot(dac, ch, label=label)
        ax.relim()      # recompute limits based on data
        ax.autoscale()  # auto-scale
        canvas_scurves.draw_idle()
        canvas_scurves.flush_events()

    for l in ax.lines:
        l.remove()
    ax.set_prop_cycle(None)
    dac=scurves_data_array[:, 0]
    for ch, label in zip(scurves_data_array[:, 1:].T, col_names[1:]):
        ax.plot(dac, ch, label=label)
    ax.relim()      # recompute limits based on data
    ax.autoscale()  # auto-scale
    canvas_scurves.draw_idle()
    canvas_scurves.flush_events()
    canvas_scurves.interactive = True
    
def accurate_delay(delay_ms):
    t = perf_counter() + delay_ms/1000
    while perf_counter() < t:
        pass
    
def start_autocalibration(ui):
    global thread_scurves_auto, event_cancel_scurves, event_cancel_scurves_auto

    ui.pushButton_start_scurves_auto.setEnabled(False)
    # check board connection
    if device.read_word(100) == "00000000":
        ui.pushButton_start_scurves_auto.setEnabled(True)
        ui.msgbox("Error","No device connected!")
        return
    # check if already running
    if thread_scurves_auto.is_alive():
        event_cancel_scurves.set()
        event_cancel_scurves_auto.set()
        thread_scurves_auto.join()
        ui.pushButton_start_scurves_auto.setEnabled(True)
        ui.pushButton_start_scurves_auto.setText("autocalibration")
        return
    

    if ui.thread_alive():
        print("Another measurement is currently running, autocalibration aborted.")
        return

    # clk speed 1 MHz
    w1 = device.read_word(1)
    device.write_word(1, w1[0:4] + "11" + w1[6:])

    use_mask = ui.checkBox_maskscurves.isChecked()
    use_ctest = ui.checkBox_ctestscurves.isChecked()
    T1_T2b = not ui.checkBox_T1T2b.isChecked()

    # create bool array for ignored channels
    plot_channel = [True] * 64
    for pb in ui.groupBox_setignorescurves.findChildren(QPushButton):
        ch = ''.join(x for x in pb.objectName() if x.isdigit())
        if ch != "":
            plot_channel[int(ch)] = pb.isChecked()

    if not plot_channel.__contains__(True):
        return
    
    if T1_T2b:
        for i in range(64):
            i2c.write_register(66,i,"00010000")
    else:
        for i in range(64):
            i2c.write_register(66,i,"00100000")

    ui.pushButton_start_scurves_auto.setEnabled(True)
    ui.pushButton_start_scurves_auto.setText("stop")
    
    canvas_scurves.ax.clear()
    canvas_scurves.resize_font()
    canvas_scurves.ax.grid(True, which="both", axis="both")
    canvas_scurves.ax.set_xlabel("Threshold (DACu, 1 DACu = 250 µV)")
    canvas_scurves.ax.set_ylabel("Trigger efficiency (%)")
    
    thread_scurves_auto = threading.Thread(target=autocalibrate, daemon=True, args=(use_mask, use_ctest, plot_channel, T1_T2b,))
    thread_scurves_auto.start()
    
    threading.Thread(target=ui.set_button_start, args=(thread_scurves_auto, ui.pushButton_start_scurves_auto, "autocalibration"), daemon=True).start()

    ui.pushButton_start_scurves_auto.repaint()
    sleep(0.5)
    ui.pushButton_start_scurves_auto.setEnabled(True)

    # start thread for plot update
    col_names = [''] * (nb_channels + 1)
    col_names[0] = "DAC"
    for c in range(nb_channels):
        col_names[c + 1] = "ch" + str(c)
    threading.Thread(target=update_plot, args=(col_names,)).start()

def ScurveFit(x, mu, sigma):
    return 50 * erfc((x - mu) / (sigma * 1.414213562))

def autocalibrate(use_mask, use_ctest, plot_channel, T1_T2b):
    global scurves_data_array, thread_scurves, event_cancel_scurves, event_cancel_scurves_auto

    # force trigger on level
    w3 = device.read_word(3)
    device.write_word(3, w3[:-1] + "0")

    for i in range(64):
        i2c.write_register(i,1,"00111111")

    tstart = perf_counter()
    df_calib = i2c.df_i2c[(i2c.df_i2c["add"] < 64) & (i2c.df_i2c["subadd"] == 4)] if T1_T2b else i2c.df_i2c[(i2c.df_i2c["add"] < 64) & (i2c.df_i2c["subadd"] == 5)]
    dac6b = [int(b,2) for b in df_calib["data"]]

    #find LSB ratio dac10b/dac6b
    print(f"{'T1' if T1_T2b else 'T2'} autocalibration: step1 - 2-step LSB estimate")
    plot_ch = [False]*64
    plot_ch[0] = True
    DACu = range(0,1000,2)
    
    if T1_T2b: i2c.write_register(0,4,'00000000')
    else: i2c.write_register(0,5,'00000000')

    run(DACu, T1_T2b, use_mask, use_ctest, 3, plot_ch, None)
    if event_cancel_scurves_auto.is_set():
        event_cancel_scurves_auto.clear()
        event_cancel_scurves.clear()
        return

    ch00 = scurves_data_array[:,1]
    pos00 = min(np.where(ch00 < 50)[0])
    pos00 = DACu[pos00]
    
    if T1_T2b: i2c.write_register(0,4,'00111111')
    else: i2c.write_register(0,5,'00111111')

    run(DACu, T1_T2b, use_mask, use_ctest, 3, plot_ch, None)
    if event_cancel_scurves_auto.is_set():
        event_cancel_scurves_auto.clear()
        event_cancel_scurves.clear()
        return
    
    ch00 = scurves_data_array[:,1]
    pos63 = min(np.where(ch00 < 50)[0])
    pos63 = DACu[pos63]
    
    if T1_T2b: i2c.write_register(0,4,format(dac6b[0],'08b'))
    else: i2c.write_register(0,5,format(dac6b[0],'08b'))

    LSBratio = (pos63-pos00)/64
    print(pos00)
    print(pos63)
    print(LSBratio)

    # find scurves transition window
    print(f"{'T1' if T1_T2b else 'T2'} autocalibration: step2 - transition window")
    DACu = range(0,1023,10)
    
    thread_scurves = threading.Thread(target=run, daemon=True, args=(DACu, T1_T2b, use_mask, use_ctest, 3, plot_channel, None,))
    thread_scurves.start()
    while thread_scurves.is_alive():
        if event_cancel_scurves_auto.is_set():
            event_cancel_scurves_auto.clear()
            event_cancel_scurves.clear()
            return
        
        # test if all scurves are 0
        test = np.all(scurves_data_array[:,1:] == 0, axis=1)
        sleep(0.1)
        if test.any():
            event_cancel_scurves.set()

    thread_scurves.join()
    event_cancel_scurves.clear()

    scurves_data_array=scurves_data_array[:,~np.all(np.isnan(scurves_data_array), axis=0)]#np.nan_to_num(scurves_data_array)

    a1 = scurves_data_array[np.all(scurves_data_array[:,1:] == 100, axis=1)]
    a2 = scurves_data_array[np.all(scurves_data_array[:,1:] == 0, axis=1)]

    # plot accurate s-curves in window
    print(f"{'T1' if T1_T2b else 'T2'} autocalibration: step3 - First calibration pass")
    DACu = range(int(max(a1[:,0])-10),int(min(a2[:,0])+10),1)
   
    run(DACu, T1_T2b, use_mask, use_ctest, 3, plot_channel, None)
    if event_cancel_scurves_auto.is_set():
        event_cancel_scurves_auto.clear()
        event_cancel_scurves.clear()
        return

    # fit s-curves
    nbChn = 64
    DACu = scurves_data_array[:,0]

    pos = [0] * nbChn
    init = np.array([DACu.mean(), 1.])

    scurves_data_array = np.nan_to_num(scurves_data_array)

    try:
        for i in range(scurves_data_array.shape[1]-1):
            fit, cov = opt.curve_fit(f=ScurveFit, xdata=DACu, ydata=scurves_data_array[:,i+1], p0=init)
            pos[i] = fit[0]
    except RuntimeError:
        for i in range(scurves_data_array.shape[1]-1):
            pos[i] = DACu[0] + min(np.where(scurves_data_array[:,i+1] < 50)[0])

    mean_pos = (max(pos) + min(pos))/2

    #apply correction to calib dac and send registers
    dac_calib = [int(x - y/LSBratio) for x, y in zip(dac6b, np.round(pos - mean_pos))]
    
    for i, d in enumerate(dac_calib):
        if d < 0:
            dac_calib[i]=0
        elif d > 63:
            dac_calib[i]=63
    
    dac_calib = [format(i,'08b') for i in dac_calib]
    df_calib.iloc[:,2] = dac_calib

    i2c.write_fifo(df_calib)

    #redo for better result
    print(f"{'T1' if T1_T2b else 'T2'} autocalibration: step4 - Second calibration pass")
    DACu = range(int(mean_pos-20),int(mean_pos+20),1)
    run(DACu, T1_T2b, use_mask, use_ctest, 3, plot_channel, None,)
    if event_cancel_scurves_auto.is_set():
        event_cancel_scurves_auto.clear()
        event_cancel_scurves.clear()
        return

    #fit s-curves
    nbChn = 64
    DACu = scurves_data_array[:,0]

    pos = [0] * nbChn
    init = np.array([DACu.mean(), 1.])

    scurves_data_array = np.nan_to_num(scurves_data_array)
    
    try:
        for i in range(scurves_data_array.shape[1]-1):
            fit, cov = opt.curve_fit(f=ScurveFit, xdata=DACu, ydata=scurves_data_array[:,i+1], p0=init)
            pos[i] = fit[0]
    except RuntimeError:
        for i in range(scurves_data_array.shape[1]-1):
            pos[i] = DACu[0] + min(np.where(scurves_data_array[:,i+1] < 50)[0])

    mean_pos = (max(pos) + min(pos))/2

    #apply correction to calib dac and send registers
    dac6b = [int(b,2) for b in df_calib["data"]]
    dac_calib = [int(x - y) for x, y in zip(dac6b, np.round(pos - mean_pos))]
    
    for i, d in enumerate(dac_calib):
        if d < 0:
            dac_calib[i]=0
        elif d > 63:
            dac_calib[i]=63
    
    print(f"calib min {'T1' if T1_T2b else 'T2'}:{min(dac_calib)}")
    print(f"calib max {'T1' if T1_T2b else 'T2'}:{max(dac_calib)}")

    dac_calib = [format(i,'08b') for i in dac_calib]
    df_calib.iloc[:,2] = dac_calib

    i2c.update_from_dataframe(df_calib)
    i2c.update_from_dataframe(i2c.df_i2c)

    #plot result
    print(f"{'T1' if T1_T2b else 'T2'} autocalibration: step5 - Plot result")
    run(range(int(mean_pos-50),int(mean_pos+50),2), T1_T2b, use_mask, use_ctest, 3, plot_channel, None)
    if event_cancel_scurves_auto.is_set():
        event_cancel_scurves_auto.clear()
        event_cancel_scurves.clear()
        return
    
    tstop = perf_counter()
    print(f"s-curves calibration time: {round(tstop - tstart, 3)} seconds")
