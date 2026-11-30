/*
  nucleo_h743zi2_dental_map.h - grblHAL board map
  NUCLEO-H743ZI2 (Nucleo-144) + 5 eksen dental freze (X Y Z A B)

  grblHAL STM32H7xx surucusu (github.com/dresco/STM32H7xx) icin.
  build_firmware.ps1 bu dosyayi deponun boards/my_machine_map.h dosyasi olarak
  kopyalar ve -D BOARD_MY_MACHINE ile secer (platformio_dental.ini).

  Pin secim kurallari:
  - Kullanilmayan (Nucleo'da baska ise bagli) pinler:
      ETH RMII : PA1 PA2 PA7 PB13 PC1 PC4 PC5 PG11 PG13  (ETH_PINOUT 1)
      USB OTG  : PA11 PA12 (CN13)   ST-LINK VCP: PD8 PD9 (USART3)
      SWD: PA13 PA14 PB3   LED: PB0 PE1 PB14   Buton: PC13
  - Adim (STEP) pinleri tek portta (GPIOE), yon (DIR) pinleri tek portta
    (GPIOD) -> GPIO_MAP ile tek yazimda cikis.
  - STM32'de EXTI hatti pin NUMARASINA baglidir. Kesme ile calisan girislerin
    pin numaralari birbirinden FARKLI secildi:
      0 1 2 7 8 (limit) 9 (reset) 10 (hold) 11 (start) 12 (kapi)
      13 (motor alarm) 14 (hava) 15 (prob)
  - Yardimci (aux) G/C numaralari: fonksiyona atanmayan aux pinler tanim
    sirasina gore M64/M65 Pn ve M66 Pn numarasi alir. Bu yuzden serbest
    kalanlar (pens, ufleme, hava basinci, motor alarm) EN BASTA tanimlidir:
      M64/M65 P0 = PC9 (pens), P1 = PC10 (ufleme), P2 = PC11, P3 = PC12
      M66 P0 = PE14 (hava basinci), P1 = PF13 (motor alarm)
    Karta yukledikten sonra $pins komutuyla dogrulayin.
  - Konnektor/pin etiketleri PIN_HARITASI.md'de; UM2407 ile dogrulayin.
*/

#if N_ABC_MOTORS > 2 || N_AUTO_SQUARED
#error "Bu kart haritasi 5 eksen (XYZ + A + B) icindir, ganged/auto-squared motor yoktur."
#endif

#if TRINAMIC_ENABLE
#error "Trinamic plugin desteklenmiyor."
#endif

#define BOARD_NAME "Nucleo-H743ZI2 Dental 5X"
#define BOARD_URL "https://github.com/taylantanriverdi/a-"

#define SERIAL_PORT            32   // USART3 GPIOD: TX = 8, RX = 9 (ST-LINK VCP)
#define ETH_PINOUT              1   // Nucleo-144 RMII: PA1 PA2 PA7 PB13 PC1 PC4 PC5 PG11 PG13

// ---------------------------------------------------------------- STEP
// Port E: PE2 PE4 PE5 PE6 PE3 (Zio CN9)
#define STEP_PORT               GPIOE
#define X_STEP_PIN              2
#define Y_STEP_PIN              4
#define Z_STEP_PIN              5
#define STEP_OUTMODE            GPIO_MAP

// ---------------------------------------------------------------- DIR
// Port D: PD0 PD1 PD3 PD4 PD5 (Zio CN9)
#define DIRECTION_PORT          GPIOD
#define X_DIRECTION_PIN         0
#define Y_DIRECTION_PIN         1
#define Z_DIRECTION_PIN         3
#define DIRECTION_OUTMODE       GPIO_MAP

// ---------------------------------------------------------------- ENABLE
// Tum GMT suruculer icin ortak ENA (PD6). Donanim E-stop zinciri de ENA'yi keser.
#define STEPPERS_ENABLE_PORT    GPIOD
#define STEPPERS_ENABLE_PIN     6

// ---------------------------------------------------------------- LIMIT / HOME
// Port F: PF0 PF1 PF2 (X Y Z), PF7 PF8 (A B) - enduktif NPN proximity (opto ile)
#define LIMIT_PORT              GPIOF
#define X_LIMIT_PIN             0
#define Y_LIMIT_PIN             1
#define Z_LIMIT_PIN             2
#define LIMIT_INMODE            GPIO_MAP

// ---------------------------------------------------------------- A ekseni (M3)
#if N_ABC_MOTORS > 0
#define M3_AVAILABLE
#define M3_STEP_PORT            STEP_PORT
#define M3_STEP_PIN             6
#define M3_DIRECTION_PORT       DIRECTION_PORT
#define M3_DIRECTION_PIN        4
#define M3_LIMIT_PORT           LIMIT_PORT
#define M3_LIMIT_PIN            7
#endif

// ---------------------------------------------------------------- B ekseni (M4)
#if N_ABC_MOTORS > 1
#define M4_AVAILABLE
#define M4_STEP_PORT            STEP_PORT
#define M4_STEP_PIN             3
#define M4_DIRECTION_PORT       DIRECTION_PORT
#define M4_DIRECTION_PIN        5
#define M4_LIMIT_PORT           LIMIT_PORT
#define M4_LIMIT_PIN            8
#endif

// ---------------------------------------------------------------- AUX cikislar
// Serbest kalanlar once (M64/M65 P0..P3):
#define AUXOUTPUT0_PORT         GPIOC // P0: pens ac (pnomatik valf)  CN8 D44
#define AUXOUTPUT0_PIN          9
#define AUXOUTPUT1_PORT         GPIOC // P1: koni/pens ufleme valfi   CN8 D45
#define AUXOUTPUT1_PIN          10
#define AUXOUTPUT2_PORT         GPIOC // P2: yedek                    CN8 D46
#define AUXOUTPUT2_PIN          11
#define AUXOUTPUT3_PORT         GPIOC // P3: yedek                    CN8 D47
#define AUXOUTPUT3_PIN          12
// Fonksiyona atananlar:
#define AUXOUTPUT4_PORT         GPIOA // Spindle PWM (TIM1_CH1)       CN12 morpho
#define AUXOUTPUT4_PIN          8
#define AUXOUTPUT5_PORT         GPIOD // Spindle enable -> role -> VFD FWD
#define AUXOUTPUT5_PIN          7
#define AUXOUTPUT6_PORT         GPIOG // Spindle direction (yedek)
#define AUXOUTPUT6_PIN          2
#define AUXOUTPUT7_PORT         GPIOG // Kesim havasi (M7 mist)
#define AUXOUTPUT7_PIN          3
#define AUXOUTPUT8_PORT         GPIOC // Yedek (M8 flood)
#define AUXOUTPUT8_PIN          8

// RHZ-0.75 invertor: PWM (5 kHz) -> 0-10V modulu -> AVI; ENABLE -> role -> FWD.
#if DRIVER_SPINDLE_ENABLE & SPINDLE_PWM
#define SPINDLE_PWM_PORT        AUXOUTPUT4_PORT
#define SPINDLE_PWM_PIN         AUXOUTPUT4_PIN
#endif
#if DRIVER_SPINDLE_ENABLE & SPINDLE_ENA
#define SPINDLE_ENABLE_PORT     AUXOUTPUT5_PORT
#define SPINDLE_ENABLE_PIN      AUXOUTPUT5_PIN
#endif
#if DRIVER_SPINDLE_ENABLE & SPINDLE_DIR
#define SPINDLE_DIRECTION_PORT  AUXOUTPUT6_PORT
#define SPINDLE_DIRECTION_PIN   AUXOUTPUT6_PIN
#endif

#if COOLANT_ENABLE & COOLANT_MIST
#define COOLANT_MIST_PORT       AUXOUTPUT7_PORT
#define COOLANT_MIST_PIN        AUXOUTPUT7_PIN
#endif
#if COOLANT_ENABLE & COOLANT_FLOOD
#define COOLANT_FLOOD_PORT      AUXOUTPUT8_PORT
#define COOLANT_FLOOD_PIN       AUXOUTPUT8_PIN
#endif

// ---------------------------------------------------------------- AUX girisler
// Serbest kalanlar once (M66 P0..P1):
#define AUXINPUT0_PORT          GPIOE // P0: hava basinc salteri        CN10 D38
#define AUXINPUT0_PIN           14
#define AUXINPUT1_PORT          GPIOF // P1: GMT motor alarm (ALM)      CN10 D7
#define AUXINPUT1_PIN           13
// Fonksiyona atananlar:
#define AUXINPUT2_PORT          GPIOE // Prob: takim boyu sensoru      CN10 D37
#define AUXINPUT2_PIN           15
#define AUXINPUT3_PORT          GPIOF // Reset / E-stop izleme         CN9 D63
#define AUXINPUT3_PIN           9
#define AUXINPUT4_PORT          GPIOF // Feed hold                     CN9 A5
#define AUXINPUT4_PIN           10
#define AUXINPUT5_PORT          GPIOE // Cycle start                   CN10 D5
#define AUXINPUT5_PIN           11
#define AUXINPUT6_PORT          GPIOE // Kapi (SAFETY_DOOR_ENABLE ile)  CN10 D39
#define AUXINPUT6_PIN           12

#if PROBE_ENABLE
#define PROBE_PORT              AUXINPUT2_PORT
#define PROBE_PIN               AUXINPUT2_PIN
#endif
#if CONTROL_ENABLE & CONTROL_HALT
#define RESET_PORT              AUXINPUT3_PORT
#define RESET_PIN               AUXINPUT3_PIN
#endif
#if CONTROL_ENABLE & CONTROL_FEED_HOLD
#define FEED_HOLD_PORT          AUXINPUT4_PORT
#define FEED_HOLD_PIN           AUXINPUT4_PIN
#endif
#if CONTROL_ENABLE & CONTROL_CYCLE_START
#define CYCLE_START_PORT        AUXINPUT5_PORT
#define CYCLE_START_PIN         AUXINPUT5_PIN
#endif
#if SAFETY_DOOR_ENABLE
#define SAFETY_DOOR_PORT        AUXINPUT6_PORT
#define SAFETY_DOOR_PIN         AUXINPUT6_PIN
#endif

// SD kart yok (Nucleo'da SDMMC soketi yok).
// Ethernet: Nucleo uzerindeki LAN8742A PHY (RMII), ETH_PINOUT 1.
