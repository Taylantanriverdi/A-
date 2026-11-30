/*
  nucleo_h743zi2_dental_map.h - grblHAL board map
  NUCLEO-H743ZI2 (Nucleo-144) + 5 eksen dental freze (X Y Z A B)

  Bu dosya grblHAL STM32H7xx surucusu (github.com/grblHAL/STM32H7xx) icin
  yazilmistir. build_firmware.bat bu dosyayi Inc/boards/my_machine_map.h
  olarak kopyalar ve BOARD_MY_MACHINE ile secer.

  !!! BU DOSYA BULUTTA YAZILDI, HENUZ DERLENMEDI. Kullanicinin PC'sinde
  !!! build_firmware.bat ile derlenecek. Derleme hatasi olursa build_log.txt
  !!! dosyasinin son 50 satiri geri bildirilmeli.

  Pin secim kurallari:
  - Kullanilmayan (Nucleo'da baska ise bagli) pinler:
      ETH RMII : PA1 PA2 PA7 PB13 PC1 PC4 PC5 PG11 PG13
      USB OTG  : PA9 PA10 PA11 PA12 PG6 PG7
      ST-LINK  : PD8 PD9 (VCP)   SWD: PA13 PA14 PB3
      LED      : PB0 PE1 PB14    Buton: PC13   Kristal: PC14 PC15 PH0 PH1
  - Adim (STEP) pinleri tek portta (GPIOE) -> GPIO_MAP ile tek yazimda cikis.
  - Yon (DIR) pinleri tek portta (GPIOD) -> GPIO_MAP.
  - STM32'de EXTI hatti pin NUMARASINA baglidir (port fark etmez). Kesme ile
    calisan tum girislerin pin numaralari birbirinden FARKLI secildi:
      0 1 2 7 8 (limit) 9 (reset) 10 (hold) 11 (start) 12 (door)
      13 (motor alarm / aux1) 14 (hava / aux0) 15 (probe)
  - Konnektor/pin etiketleri PIN_HARITASI.md'de; UM2407 ile dogrulayin.
*/

#if N_ABC_MOTORS > 2 || N_AUTO_SQUARED
#error "Bu kart haritasi 5 eksen (XYZ + A + B) icindir, ganged/auto-squared motor yoktur."
#endif

#define BOARD_NAME "Nucleo-H743ZI2 Dental 5X"
#define BOARD_URL "https://github.com/taylantanriverdi/a-"

#define HAS_BOARD_INIT 0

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
#define STEPPERS_ENABLE_OUTMODE GPIO_SINGLE

// ---------------------------------------------------------------- LIMIT / HOME
// Port F: PF0 PF1 PF2 (X Y Z), PF7 PF8 (A B) - endüktif NPN proximity (opto ile)
#define LIMIT_PORT              GPIOF
#define X_LIMIT_PIN             0
#define Y_LIMIT_PIN             1
#define Z_LIMIT_PIN             2
#define LIMIT_INMODE            GPIO_MAP

// ---------------------------------------------------------------- A ekseni (M3)
#if N_ABC_MOTORS > 0
#define M3_AVAILABLE
#define M3_STEP_PORT            GPIOE
#define M3_STEP_PIN             6
#define M3_DIRECTION_PORT       GPIOD
#define M3_DIRECTION_PIN        4
#define M3_LIMIT_PORT           GPIOF
#define M3_LIMIT_PIN            7
#endif

// ---------------------------------------------------------------- B ekseni (M4)
#if N_ABC_MOTORS > 1
#define M4_AVAILABLE
#define M4_STEP_PORT            GPIOE
#define M4_STEP_PIN             3
#define M4_DIRECTION_PORT       GPIOD
#define M4_DIRECTION_PIN        5
#define M4_LIMIT_PORT           GPIOF
#define M4_LIMIT_PIN            8
#endif

// ---------------------------------------------------------------- AUX cikislar
// M64/M65 P0..P3
// P0: Pens ac (pnomatik valf)       PC9  (CN8 D44)
// P1: Koni / pens ufleme valfi       PC10 (CN8 D45)
// P2: Yedek                          PC11 (CN8 D46)
// P3: Yedek                          PC12 (CN8 D47)
#define AUXOUTPUT0_PORT         GPIOC
#define AUXOUTPUT0_PIN          9
#define AUXOUTPUT1_PORT         GPIOC
#define AUXOUTPUT1_PIN          10
#define AUXOUTPUT2_PORT         GPIOC
#define AUXOUTPUT2_PIN          11
#define AUXOUTPUT3_PORT         GPIOC
#define AUXOUTPUT3_PIN          12

// ---------------------------------------------------------------- Spindle
// RHZ-0.75 invertor: PWM (5 kHz) -> 0-10V modulu -> AVI; ENABLE -> role -> FWD.
#if !defined(DRIVER_SPINDLE_ENABLE) || (DRIVER_SPINDLE_ENABLE & SPINDLE_ENA)
#define SPINDLE_ENABLE_PORT     GPIOD
#define SPINDLE_ENABLE_PIN      7
#endif
#if !defined(DRIVER_SPINDLE_ENABLE) || (DRIVER_SPINDLE_ENABLE & SPINDLE_DIR)
#define SPINDLE_DIRECTION_PORT  GPIOG
#define SPINDLE_DIRECTION_PIN   2
#endif
#if !defined(DRIVER_SPINDLE_ENABLE) || (DRIVER_SPINDLE_ENABLE & SPINDLE_PWM)
// PA8 = TIM1_CH1 (CN12 morpho). Surucu bu pini desteklemezse (derleme hatasi
// "unsupported spindle PWM pin" vb.) alternatif: PE9 = TIM1_CH1 (CN10 D6).
#define SPINDLE_PWM_PORT_BASE   GPIOA_BASE
#define SPINDLE_PWM_PIN         8
#endif

// ---------------------------------------------------------------- Sogutma
// M7 (mist) = kesim havasi valfi, M8 (flood) = yedek
#if !defined(COOLANT_ENABLE) || (COOLANT_ENABLE & COOLANT_MIST)
#define COOLANT_MIST_PORT       GPIOG
#define COOLANT_MIST_PIN        3
#endif
#if !defined(COOLANT_ENABLE) || (COOLANT_ENABLE & COOLANT_FLOOD)
#define COOLANT_FLOOD_PORT      GPIOC
#define COOLANT_FLOOD_PIN       8
#endif

// ---------------------------------------------------------------- Kontrol girisleri
// RESET = E-stop zincirinin izleme kontagi (donanim zinciri ayrica ENA ve VFD'yi keser)
#define RESET_PORT              GPIOF
#define RESET_PIN               9
#define FEED_HOLD_PORT          GPIOF
#define FEED_HOLD_PIN           10
#define CYCLE_START_PORT        GPIOE
#define CYCLE_START_PIN         11
#if SAFETY_DOOR_ENABLE
#define SAFETY_DOOR_PORT        GPIOE
#define SAFETY_DOOR_PIN         12
#endif
#define CONTROL_INMODE          GPIO_SINGLE

// ---------------------------------------------------------------- AUX girisler
// M66 P0: hava basinc salteri   PE14 (CN10 D38)
// M66 P1: GMT motor alarm (ALM) zinciri  PF13 (CN10 D7)
#define AUXINPUT0_PORT          GPIOE
#define AUXINPUT0_PIN           14
#define AUXINPUT1_PORT          GPIOF
#define AUXINPUT1_PIN           13

// ---------------------------------------------------------------- Prob
// Takim boyu sensoru
#define PROBE_PORT              GPIOE
#define PROBE_PIN               15

// SD kart yok (Nucleo'da SDMMC soketi yok).
// Ethernet: Nucleo uzerindeki LAN8742A PHY (RMII) - surucunun varsayilan ETH pinleri.
