/*
  my_machine.h - Dental 5X secenekleri (BILGI AMACLI)

  dresco/STM32H7xx deposunda platformio.ini [common] bolumu OVERRIDE_MY_MACHINE
  tanimlar; bu dosya derlemede KULLANILMAZ. Gecerli ayarlar
  platformio_dental.ini icindeki -D bayraklaridir. Bu dosya Arduino/STM32Cube IDE
  ile elle derleme yapilacaksa referans olarak duruyor.
*/

#ifndef _MY_MACHINE_H_
#define _MY_MACHINE_H_

// Kart haritasi: Inc/boards/my_machine_map.h (= nucleo_h743zi2_dental_map.h)
#define BOARD_MY_MACHINE

// --- Eksenler -------------------------------------------------------------
#define N_AXIS 5                // X Y Z A B
#define AXIS_REMAP_ABC2UVW 0

// --- Haberlesme -----------------------------------------------------------
#define USB_SERIAL_CDC      1   // USB (ST-LINK degil, kullanici USB konnektoru CN13)
#define ETHERNET_ENABLE     1   // Nucleo uzerindeki RJ45 (LAN8742A, RMII)
#define TELNET_ENABLE       1   // PC yazilimi (DentalMill) port 23 ile baglanir
#define WEBSOCKET_ENABLE    1   // ioSender/web arayuzleri icin (port 81)
#define FTP_ENABLE          0
#define HTTP_ENABLE         0
#define MDNS_ENABLE         0
#define SDCARD_ENABLE       0   // Nucleo'da SD soketi yok

// Varsayilan ag ayarlari ($300-$310 ile sonradan degistirilebilir)
#define NETWORK_HOSTNAME    "DentalMill"
#define NETWORK_IPMODE      0   // 0 = sabit IP, 1 = DHCP, 2 = AutoIP
#define NETWORK_IP          "192.168.1.50"
#define NETWORK_GATEWAY     "192.168.1.1"
#define NETWORK_MASK        "255.255.255.0"
#define NETWORK_TELNET_PORT 23
#define NETWORK_WEBSOCKET_PORT 81

// --- G-code / ozellikler -----------------------------------------------------
#define NGC_EXPRESSIONS_ENABLE 1 // #<degisken>, O-kodlari, #5061.. prob sonucu
#define NGC_PARAMETERS_ENABLE  1
#define PROBE_ENABLE        1    // takim boyu sensoru (G38.2/G38.3)
#define SAFETY_DOOR_ENABLE  0    // kapi switchi takilinca 1 yapin
#define ESTOP_ENABLE        1    // RESET girisi E-stop gibi davransin (alarm + kilit)

// Takim degisimi PC yazilimi (DentalMill) tarafindan G53/M64/M66/G38 ile yapilir.
// grblHAL'in kendi takim degisim plugin'i kullanilmaz; M6 gonderilmez, M61 Qn kullanilir.
#define TOOL_LENGTH_OFFSET_AXIS -1

// Spindle: tek yonlu PWM spindle (VFD analog giris)
#define SPINDLE0_ENABLE     SPINDLE_PWM0
#define VFD_ENABLE          0    // Modbus VFD kullanilmiyor (RHZ-0.75 analog)

// Ek giris/cikislar (M62-M66)
#define N_AUX_OUT_MAX       4
#define N_AUX_IN_MAX        2

// Homing: proximity switchler limit girisine bagli. Sira $44-$48 ile ayarlanir.
#define HOMING_ENABLE       1

// Klavye/ekran plugin'leri yok
#define KEYPAD_ENABLE       0
#define MPG_ENABLE          0
#define ODOMETER_ENABLE     0
#define PLASMA_ENABLE       0
#define LASER_COOLANT_ENABLE 0
#define EEPROM_ENABLE       0    // ayarlar dahili flash'ta saklanir

#endif // _MY_MACHINE_H_
