from time import sleep
import pandas as pd
import numpy as np
import uiroc.device as device
import uiroc.i2c as i2c
import threading
from tempfile import gettempdir
from uiroc.weedgets import WFigureCanvas
from matplotlib.figure import Figure
import adc
from mpl_toolkits.axes_grid1 import make_axes_locatable

thread_holdscan = threading.Thread()
event_cancel_holdscan = threading.Event()
hg, lg = [], []
holdscan_data_array = np.array
holdscan_heatmap = np.array
canvas_holdscan = WFigureCanvas(Figure())
canvas_heatmap = WFigureCanvas(Figure())
cb = None


def init(ui, window):
    # get temp directory path for default data save path
    temp_path = gettempdir()
    temp_path = temp_path.replace("\\","/")  # windows OS only

    ui.lineEdit_holdscansavepath.setText(temp_path + "/holdscan.csv")
    ui.pushButton_holdscansavepath.clicked.connect(lambda: ui.set_savepath(window, ui.pushButton_holdscansavepath))
    ui.checkBox_holdext.stateChanged.connect(lambda state: set_max_holdscan(ui, state))
    ui.pushButton_start_holdscan.clicked.connect(lambda: start(ui))
    
    ui.checkBox_peakSensing.setVisible(False)
    ui.checkBox_synchroTrigger.setVisible(False)

    ui.init_canvas(canvas_holdscan, ui.widget_holdscanplot)
    canvas_holdscan.ax.set_xlabel("Delay code (LSB)")
    canvas_holdscan.ax.set_ylabel("Amplitude (mV)")
    canvas_holdscan.figure.tight_layout(rect=(0,0,1,0.92))
    
    ui.init_canvas(canvas_heatmap, ui.widget_holdscanheat)
    canvas_heatmap.figure.clear()
    canvas_heatmap.figure.subplots(1, 2, width_ratios=[0.95,0.05])
    canvas_heatmap.figure.axes[0].set_xlabel("Delay code (LSB)")
    canvas_heatmap.figure.axes[0].set_ylabel("Amplitude (mV)")
    canvas_heatmap.figure.tight_layout()
    bbox = canvas_heatmap.figure.axes[0].get_position()
    canvas_heatmap.figure.axes[1].set_position([bbox.width + bbox.xmin + 0.02, bbox.ymin, 0.02, bbox.height])

def set_max_holdscan(ui, state):
    # modify max value
    ui.lineEdit_holdscanmax.setProperty("max", 4095 if state else 255)
    ui.lineEdit_holdscanmin.setProperty("max", 4095 if state else 255)
    ui.lineEdit_holdscanstep.setProperty("max", 4095 if state else 255)
    # init to register the max change
    ui.lineEdit_holdscanmax.init()
    ui.lineEdit_holdscanmin.init()
    ui.lineEdit_holdscanstep.init()
    if int(ui.lineEdit_holdscanmax.text()) > ui.lineEdit_holdscanmax.property("max"):
        ui.lineEdit_holdscanmax.setText(str(ui.lineEdit_holdscanmax.property("max")))
    if int(ui.lineEdit_holdscanmin.text()) > int(ui.lineEdit_holdscanmax.text()):
        ui.lineEdit_holdscanmin.setText(str(int(ui.lineEdit_holdscanmax.text())-1))
    if int(ui.lineEdit_holdscanstep.text()) > int(ui.lineEdit_holdscanmax.text())-int(ui.lineEdit_holdscanmin.text()):
        ui.lineEdit_holdscanstep.setText(str(int(ui.lineEdit_holdscanmax.text())-int(ui.lineEdit_holdscanmin.text())))

    ui.checkBox_peakSensing.setVisible(state)
    ui.checkBox_synchroTrigger.setVisible(state)

def start(ui):
    global thread_holdscan, event_cancel_holdscan, nb_acq

    ui.pushButton_start_holdscan.setEnabled(False)

    # check board connection
    if device.read_word(100) == "00000000":
        ui.pushButton_start_holdscan.setEnabled(True)
        ui.msgbox("Error","No device connected!")
        return

    # check if already running
    if thread_holdscan.is_alive():
        event_cancel_holdscan.set()
        adc.event_cancel_adc.set()
        thread_holdscan.join()
        ui.pushButton_start_holdscan.setEnabled(True)
        return

    # check if another thread is running
    if ui.thread_alive():
        print("Another measurement is currently running, hold scan aborted.")
        return

    # get min, max and step
    min = int(ui.lineEdit_holdscanmin.text())
    max = int(ui.lineEdit_holdscanmax.text())
    step = int(ui.lineEdit_holdscanstep.text())
    if min < 0:
        min = 0
    if max > (255 + int(ui.checkBox_holdext.isChecked())*3840):
        max = (255 + int(ui.checkBox_holdext.isChecked())*3840)
    if min > max:
        min = int(ui.lineEdit_holdscanmax.text())
        max = int(ui.lineEdit_holdscanmin.text())
    if step > (max - min):
        step = max - min

    ui.lineEdit_holdscanmin.setText(str(min))
    ui.lineEdit_holdscanmax.setText(str(max))
    ui.lineEdit_holdscanstep.setText(str(step))

    # create hold values vector
    hold = np.arange(min, max, step, dtype=int)
    if not hold.__contains__(max):
        hold = np.append(hold, max)

    nb_acq = int(ui.lineEdit_holdscanacq.text())

    ui.pushButton_start_holdscan.setText("stop")

    channel = ui.spinBox_hold_scan_channel.value()
    external = ui.checkBox_holdext.isChecked()
    peak_sensing = ui.checkBox_peakSensing.isChecked()
    synchro_trigger = ui.checkBox_synchroTrigger.isChecked()
    
    device.write_word(22, "00" + format(channel, '06b'))

    # Start acquisition in a different thread
    if external:
        thread_holdscan = threading.Thread(target = run_external, daemon = True, args = (hold, channel, peak_sensing, synchro_trigger, ui.lineEdit_holdscansavepath.text(), ))
    else:
        thread_holdscan = threading.Thread(target = run_internal, daemon = True, args = (hold, channel, ui.lineEdit_holdscansavepath.text(), ))
    
    thread_holdscan.start()
        
    threading.Thread(target=ui.set_button_start, args=(thread_holdscan, ui.pushButton_start_holdscan), daemon=True).start()
    ui.pushButton_start_holdscan.repaint()
    sleep(0.5)
    ui.pushButton_start_holdscan.setEnabled(True)

    # start thread for plot update
    col_names=["hold","HG","LG"]
    threading.Thread(target=update_plot, args=(col_names,)).start()

def run_internal(hold, channel, savefilename):
    global holdscan_data_array, holdscan_heatmap

    print("start holdscan (internal)")
    # Set internal hold parameters
    i2c65_12 = i2c.read_register(65, 12)
    i2c.write_register(65, 12, i2c65_12[:2]+ "10" + i2c65_12[4:])
    # conv delay
    device.write_word(31, "11111111")
    # create array to store results
    holdscan_data_array = np.empty((len(hold), 3))
    holdscan_data_array[:] = np.nan
    holdscan_data_array[:, 0] = hold[:]

    holdscan_heatmap = np.empty((4096, len(hold)+1))
    holdscan_heatmap[:] = np.nan
    heat_bins = np.arange(0, 1024, 0.25)
    holdscan_heatmap[0, 1:] = hold[:]
    holdscan_heatmap[1:, 0] = heat_bins[:-1]

    device.write_word(25, "01110100")

    w23 = device.read_word(23)
    # internal hold mode
    device.write_word(23, "00"+w23[2:])
    # w30 contains MSB hold delay, store to reuse
    w30 = device.read_word(30)

    col_names=["hold","HG","LG"]
    df_out = pd.DataFrame(holdscan_data_array, columns=col_names)
    i=0
    
    for i, h in enumerate(hold):
        hold_bin = "{0:012b}".format(h)
        device.write_word(26, hold_bin[4:])
        device.write_word(30, w30[0] + hold_bin[:4] + w30[5:])
        
        out = adc.daq(nb_acq)
        
        if len(out) > 0:
            out = [format(elt, 'x')+'\n' for elt in out]
            hg, lg = get_hg_lg(out)
            hgaverage=0
            lgaverage=0
            for j in range(len(hg[channel])):
                hgaverage += int(hg[channel][j])
                lgaverage += int(lg[channel][j])
            holdscan_data_array[i,1], holdscan_data_array[i,2] = hgaverage/len(hg[channel]), lgaverage/len(lg[channel])
            hist, b = np.histogram(hg[channel], bins=heat_bins)
            holdscan_heatmap[1:, i+1] = hist[:]
            
        if event_cancel_holdscan.is_set():
            event_cancel_holdscan.clear()
            break
        
    if adc.event_cancel_adc.is_set():
        adc.event_cancel_adc.clear()

    df_out.to_csv(savefilename, index=False)
    print(f"holdscan finished, output file: {savefilename}")
    i2c.update_from_dataframe(i2c.df_i2c)
    
    pd.DataFrame(holdscan_heatmap).to_csv(savefilename[:-4] + "_heatmap.csv", index=False, header=False)

def run_external(hold, channel, peak_sensing, synchro_trigger, savefilename):
    global holdscan_data_array, holdscan_heatmap
    
    print("start holdscan (external)")
    # sel hold ext and trig ext in ASIC i2c
    w62 = i2c.read_register(65, 12)
    i2c.write_register(65, 12, w62[:2]+ "01" + "0000")

    # conv delay
    device.write_word(31, "00000100")

    # create array to store results
    holdscan_data_array = np.empty((len(hold), 3))
    holdscan_data_array[:] = np.nan
    holdscan_data_array[:, 0] = hold[:]

    holdscan_heatmap = np.empty((4096, len(hold)+1))
    holdscan_heatmap[:] = np.nan
    heat_bins = np.arange(0, 1024, 0.25)
    holdscan_heatmap[0, 1:] = hold[:]
    holdscan_heatmap[1:, 0] = heat_bins[:-1]

    if peak_sensing:
        device.write_word(25, "01111100") # send external trigger
    else:
        device.write_word(25, "01111000") # do not send external trigger
    
    # external hold mode
    w23 = device.read_word(23)
    device.write_word(23, "01" + w23[2:])
    # w30 contains MSB hold delay, store to reuse
    w30 = device.read_word(30)

    col_names=["hold","HG","LG"]
    df_out = pd.DataFrame(holdscan_data_array, columns=col_names)
    i=0

    for i, h in enumerate(hold):
        hold_bin = "{0:012b}".format(h)
        device.write_word(26, hold_bin[4:])
        device.write_word(30, w30[0] + hold_bin[:4] + w30[5:])
        
        out = adc.daq(nb_acq, synchro_trigger)
        
        if len(out) > 0:
            out = [format(elt, 'x')+'\n' for elt in out]
            hg, lg = get_hg_lg(out)
            hgaverage=0
            lgaverage=0
            for j in range(len(hg[channel])):
                hgaverage += int(hg[channel][j])
                lgaverage += int(lg[channel][j])
            holdscan_data_array[i,1], holdscan_data_array[i,2] = hgaverage/len(hg[channel]), lgaverage/len(lg[channel])
            hist, b = np.histogram(hg[channel], bins=heat_bins)
            holdscan_heatmap[1:, i+1] = hist[:]
            
        if event_cancel_holdscan.is_set():
            event_cancel_holdscan.clear()
            break
        
    if adc.event_cancel_adc.is_set():
        adc.event_cancel_adc.clear()

    df_out.to_csv(savefilename, index=False)
    print(f"holdscan finished, output file: {savefilename}")
    i2c.update_from_dataframe(i2c.df_i2c)
    
    pd.DataFrame(holdscan_heatmap).to_csv(savefilename[:-4] + "_heatmap.csv", index=False, header=False)


def update_plot(col_names):
    global canvas_holdscan, holdscan_data_array, thread_holdscan, holdscan_heatmap, cb
    hold = holdscan_data_array[:, 0]
    ax = canvas_holdscan.figure.axes[0]
    canvas_holdscan.interactive = False
    while thread_holdscan.is_alive():
        sleep(0.5)
        for l in ax.lines:
            l.remove()
        ax.set_prop_cycle(None)
        for data, label in zip(holdscan_data_array[:, 1:].T, col_names[1:]):
                ax.plot(hold, data, label=label)
        ax.relim()      # recompute limits based on data
        ax.autoscale()  # auto-scale
        canvas_holdscan.draw_idle()
        canvas_holdscan.flush_events()

    for l in ax.lines:
        l.remove()
    ax.set_prop_cycle(None)
    for data, label in zip(holdscan_data_array[:, 1:].T, col_names[1:]):
            ax.plot(hold, data, label=label)
    ax.relim()      # recompute limits based on data
    ax.autoscale()  # auto-scale
    canvas_holdscan.draw_idle()
    canvas_holdscan.flush_events()
    canvas_holdscan.interactive = True

    canvas_heatmap.figure.axes[0].clear()
    canvas_heatmap.figure.axes[1].clear()
    ax = canvas_heatmap.figure.axes[0]
    ax.set_xlabel("Delay code (LSB)")
    ax.set_ylabel("Amplitude (mV)")

    heatmap = pd.DataFrame(data=holdscan_heatmap[1:,1:],index=holdscan_heatmap[1:,0],columns=holdscan_heatmap[0,1:])
    # select only relevant data
    yaxis = (heatmap.loc[(heatmap!=0).any(axis=1)].index.values)*4
    ymin = int(yaxis.min())
    ymax = int(yaxis.max())
    heatmap = heatmap.iloc[ymin:ymax, :]
    # remove zeros to avoid purple background
    heatmap = heatmap.replace(0, np.nan)

    hm = ax.pcolormesh(heatmap.columns.values, heatmap.index.values, heatmap.iloc[:-1,:-1], cmap="rainbow")
    canvas_heatmap.figure.colorbar(hm, cax = canvas_heatmap.figure.axes[1], pad = 0)
    
    canvas_heatmap.draw_idle()
    canvas_heatmap.flush_events()

# Decode acquisition
def get_hg_lg(out: bytes) -> list:
    hg = [[] for i in range (64)]
    lg = [[] for i in range (64)]
    chn=0
    for i in range(0, len(out)-3, 4):
        framelg = out[i][:-1].zfill(2) + out[i+1][:-1].zfill(2)
        framehg = out[i+2][:-1].zfill(2) + out[i+3][:-1].zfill(2)
        lg[chn].append(0.25*int(framelg, 16))
        hg[chn].append(0.25*int(framehg, 16))
        if chn == 63 :
            chn = 0
        else :
            chn += 1
    return hg, lg
    