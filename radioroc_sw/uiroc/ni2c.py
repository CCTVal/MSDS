
import time
import csv

import uiroc.ndevice as ndevice
import uiroc.device  as device

# It is legitimate to override these constants, if the firmware moved them to
# alternate registers, and as long as the override is done before any attemp
# at connecting to a device.
SLOW_CONTROL_ADDR_ENABLE   =  0
SLOW_CONTROL_ADDR_STATUS   =  4
SLOW_CONTROL_ADDR_WRITE    = 56
SLOW_CONTROL_ADDR_READ     = 55
SLOW_CONTROL_ADDR_SETTINGS = 60

SLOW_CONTROL_ENABLE_CLOCK = 0x40

SLOW_CONTROL_STATUS_END = 0x01

SLOW_CONTROL_SETTINGS_DEFAULT = 0x00
SLOW_CONTROL_SETTINGS_START   = 0x02
SLOW_CONTROL_SETTINGS_STOP    = 0x04

SLOW_CONTROL_WAIT_ITER : int   = 1024
SLOW_CONTROL_WAIT_TIME : float = 0.05

def undefault_device (dev : ndevice.Device = None) -> ndevice.Device :
    if dev is None :
        return device.device
    return dev

def enable_i2c_clock (device : ndevice.Device) -> None :
    device = undefault_device(device)
    word = device.read_word_inner(SLOW_CONTROL_ADDR_ENABLE)
    word |= SLOW_CONTROL_ENABLE_CLOCK
    device.write_word_inner(SLOW_CONTROL_ADDR_ENABLE, word)
    return

def disable_i2c_clock (device : ndevice.Device) -> None :
    device = undefault_device(device)
    word = device.read_word_inner(SLOW_CONTROL_ADDR_ENABLE)
    word &= ~SLOW_CONTROL_ENABLE_CLOCK
    device.write_word_inner(SLOW_CONTROL_ADDR_ENABLE, word)
    return

def get_i2c_done (device : ndevice.Device) -> int :
    device = undefault_device(device)
    word = device.read_word_inner(SLOW_CONTROL_ADDR_STATUS)
    word = word & SLOW_CONTROL_STATUS_END
    return word

def wait_until_i2c_done (device : ndevice.Device) -> bool :
    for i in range(0, SLOW_CONTROL_WAIT_ITER) :
        end = get_i2c_done(device)
        if end == 1 :
            return True
        # No sleeping in this loop. It destroys performance.
        #time.sleep(SLOW_CONTROL_WAIT_TIME)
        pass
    return False

class Configuration :

    def __init__ (self) -> None :
        self.registers = {}
        return

    def set_register (self, address : int, subaddress : int, data : int) -> None :
        assert isinstance(address,    int) and (0 <= address    <= 255)
        assert isinstance(subaddress, int) and (0 <= subaddress <= 255)
        assert isinstance(data,       int) and (0 <= data       <= 255)
        full_address = (address, subaddress)
        self.registers[full_address] = data
        return

    def get_register (self, address : int, subaddress : int) -> int :
        assert isinstance(address,    int) and (0 <= address    <= 255)
        assert isinstance(subaddress, int) and (0 <= subaddress <= 255)
        full_address = (address, subaddress)
        return self.registers[full_address]

    def load_from_csv (self, file : str) -> None :
        with open(file, newline='') as csvfile :
            reader = csv.reader(csvfile, delimiter=',')
            header = next(reader)
            assert header[0] == "add"
            assert header[1] == "subadd"
            assert header[2] == "data"
            for row in reader :
                address    = int(row[0], base=10)
                subaddress = int(row[1], base=10)
                data       = int(row[2], base=2)
                self.set_register(address, subaddress, data)
                pass
            pass
        return

    def write_as_csv (self, file : str) -> None :
        with open(file, "w", newline='') as csvfile :
            writer = csv.writer(csvfile, delimiter=',')
            writer.writerow(["add", "subadd", "data"])
            for full_address, data in self.registers.items() :
                row = []
                row.append(str(full_address[0]))
                row.append(str(full_address[1]))
                row.append("{:08b}".format(data))
                writer.writerow(row)
                pass
            pass
        return

class SlowControl :

    def __init__ (self, chip_id : int, device : ndevice.Device = None) -> None :
        assert isinstance(chip_id, int) and (0 <= chip_id <= 15)
        self.chip_id = chip_id
        self.config  = Configuration()
        self.device  = device
        return

    def write_register (self, address : int, subaddress : int, data : int) -> None :
        assert isinstance(address,    int) and (0 <= address    <= 255)
        assert isinstance(subaddress, int) and (0 <= subaddress <= 255)
        assert isinstance(data,       int) and (0 <= data       <= 255)
        device = undefault_device(self.device)
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_DEFAULT)
        enable_i2c_clock(device)
        i2c_data = (0 << 31) | (self.chip_id << 24) | (address << 16) | (subaddress << 8) | (data << 0)
        i2c_data = i2c_data.to_bytes(4, byteorder="big")
        device.write_words(SLOW_CONTROL_ADDR_WRITE, i2c_data, len(i2c_data))
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_START)
        ok = wait_until_i2c_done(self.device)
        if not ok :
            print("Timeout")
            pass
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_STOP)
        disable_i2c_clock(device)
        self.config.set_register(address, subaddress, data)
        return

    def read_register (self, address : int, subaddress : int) -> int :
        assert isinstance(address,    int) and (0 <= address    <= 255)
        assert isinstance(subaddress, int) and (0 <= subaddress <= 255)
        device = undefault_device(self.device)
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_DEFAULT)
        enable_i2c_clock(device)
        i2c_data = (1 << 31) | (self.chip_id << 24) | (address << 16) | (subaddress << 8)
        i2c_data = i2c_data.to_bytes(4, byteorder="big")
        device.write_words(SLOW_CONTROL_ADDR_WRITE, i2c_data, len(i2c_data))
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_START)
        ok = wait_until_i2c_done(self.device)
        if not ok :
            print("Timeout")
            pass
        data = device.read_word_inner(SLOW_CONTROL_ADDR_READ)
        device.write_word_inner(SLOW_CONTROL_ADDR_SETTINGS, SLOW_CONTROL_SETTINGS_STOP)
        disable_i2c_clock(device)
        return data

    def set_configuration (self, new_config : Configuration) -> None :
        self.config = new_config
        for full_address, data in self.config.registers.items() :
            self.write_register(full_address[0], full_address[1], data)
            pass
        return

    def check_configuration (self) -> bool :
        errors = 0
        for full_address, _ in self.config.registers.items() :
            address    = full_address[0]
            subaddress = full_address[1]
            data_expected = self.config.get_register(address, subaddress)
            data_actual   = self.read_register(address, subaddress)
            if data_actual != data_expected :
                print("Configuration error at ({:}, {:}), got {:02x}, expected {:02x}.".format(address, subaddress, data_actual, data_expected))
                errors += 1
                pass
            pass
        if errors != 0 :
            return False
        return True

