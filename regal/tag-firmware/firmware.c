/* DRK Kisten-Tag: Firmware für Ebyte E73-2G4M04S1B (nRF52832), ohne Nordic-SDK und ohne SoftDevice.
 *
 * Der Tag sendet nur ("Beacon"), er empfängt nichts und lässt sich nicht verbinden.
 *   in Ruhe      alle 3 s ein kurzes Signal
 *   in Bewegung  alle 0,5 s, bis 20 s lang keine Erschütterung mehr kommt
 *
 * Nutzdaten (Manufacturer Specific Data, Firmen-Kennung 0xFFFF = interne Nutzung):
 *   'D' 'R' | Version 1 | Tag-Nummer (4 Byte) | Batterie in 20-mV-Schritten (0 = unbekannt) | Bewegungszähler (2 Byte, LE) | Flags
 *   Flags: Bit 0 = gerade in Bewegung
 */
#include <stdint.h>
#include <string.h>
#include "nrf.h"

#define PIN_MOTION      3u       /* P0.03: Erschütterungsschalter SW-18010P gegen GND */
#define IDLE_MS         3000u
#define MOVE_MS         500u
#define MOVE_HOLD_MS    20000u   /* so lange nach der letzten Erschütterung gilt "in Bewegung" */
#define DEBOUNCE_MS     1000u    /* Schalter nach einem Treffer kurz abklemmen (spart Strom, falls er geschlossen liegen bleibt) */
#define BATT_EVERY_MS   600000u

#define RTC_MASK        0x00FFFFFFu
/* RTC-Vorteiler 32: 32768 / 33 = 993 Hz, für uns "Millisekunden" */

static volatile uint32_t ev_hfclk, ev_radio, ev_motion;
static uint8_t  pdu[2 + 37];
static uint32_t rnd;

/* Interrupts: Ereignis merken und löschen. Der Rücksprung weckt __WFE() sicher auf. */
void POWER_CLOCK_IRQHandler(void) { if (NRF_CLOCK->EVENTS_HFCLKSTARTED) { NRF_CLOCK->EVENTS_HFCLKSTARTED = 0; (void)NRF_CLOCK->EVENTS_HFCLKSTARTED; ev_hfclk = 1; } }
void RADIO_IRQHandler(void)       { if (NRF_RADIO->EVENTS_DISABLED)     { NRF_RADIO->EVENTS_DISABLED = 0;     (void)NRF_RADIO->EVENTS_DISABLED;     ev_radio = 1; } }
void RTC1_IRQHandler(void)        { if (NRF_RTC1->EVENTS_COMPARE[0])    { NRF_RTC1->EVENTS_COMPARE[0] = 0;    (void)NRF_RTC1->EVENTS_COMPARE[0]; } }
static void motion_sense(int on) {
  NRF_P0->PIN_CNF[PIN_MOTION] = (GPIO_PIN_CNF_DIR_Input << GPIO_PIN_CNF_DIR_Pos)
    | ((on ? GPIO_PIN_CNF_INPUT_Connect : GPIO_PIN_CNF_INPUT_Disconnect) << GPIO_PIN_CNF_INPUT_Pos)
    | ((on ? GPIO_PIN_CNF_PULL_Pullup : GPIO_PIN_CNF_PULL_Disabled) << GPIO_PIN_CNF_PULL_Pos)
    | ((on ? GPIO_PIN_CNF_SENSE_Low : GPIO_PIN_CNF_SENSE_Disabled) << GPIO_PIN_CNF_SENSE_Pos);
}
void GPIOTE_IRQHandler(void) {
  if (NRF_GPIOTE->EVENTS_PORT) { motion_sense(0); NRF_GPIOTE->EVENTS_PORT = 0; (void)NRF_GPIOTE->EVENTS_PORT; ev_motion = 1; }
}

static uint32_t now(void) { return NRF_RTC1->COUNTER; }
static uint32_t since(uint32_t t) { return (now() - t) & RTC_MASK; }

/* Schlafen, bis die Zeit um ist oder (falls erlaubt) eine Erschütterung kommt. */
static void sleep_until(uint32_t start, uint32_t ms, int wake_on_motion) {
  NRF_RTC1->CC[0] = (start + ms) & RTC_MASK;
  while (since(start) + 2u < ms && !(wake_on_motion && ev_motion)) __WFE();
}

static void battery(uint8_t *out) {
  /* SAADC: VDD direkt, Verstärkung 1/6, interne Referenz 0,6 V, 10 Bit: 3,6 V = 1023 */
  static volatile int16_t v; v = 0;
  NRF_SAADC->ENABLE = 1;
  NRF_SAADC->RESOLUTION = SAADC_RESOLUTION_VAL_10bit;
  NRF_SAADC->CH[0].CONFIG = (SAADC_CH_CONFIG_GAIN_Gain1_6 << SAADC_CH_CONFIG_GAIN_Pos) | (SAADC_CH_CONFIG_TACQ_10us << SAADC_CH_CONFIG_TACQ_Pos);
  NRF_SAADC->CH[0].PSELN = SAADC_CH_PSELN_PSELN_NC;
  NRF_SAADC->CH[0].PSELP = SAADC_CH_PSELP_PSELP_VDD;
  NRF_SAADC->RESULT.PTR = (uint32_t)&v; NRF_SAADC->RESULT.MAXCNT = 1;
  NRF_SAADC->EVENTS_STARTED = 0; NRF_SAADC->TASKS_START = 1;
  for (uint32_t i = 0; i < 2000 && !NRF_SAADC->EVENTS_STARTED; i++) {}
  NRF_SAADC->EVENTS_END = 0; NRF_SAADC->TASKS_SAMPLE = 1;
  for (uint32_t i = 0; i < 2000 && !NRF_SAADC->EVENTS_END; i++) {}
  NRF_SAADC->EVENTS_STOPPED = 0; NRF_SAADC->TASKS_STOP = 1;
  for (uint32_t i = 0; i < 2000 && !NRF_SAADC->EVENTS_STOPPED; i++) {}
  NRF_SAADC->CH[0].PSELP = SAADC_CH_PSELP_PSELP_NC;
  NRF_SAADC->ENABLE = 0;
  int32_t mv = v > 0 ? (int32_t)v * 3600 / 1023 : 0;
  *out = (uint8_t)(mv / 20);
}

static void radio_init(void) {
  NRF_RADIO->POWER = 0; NRF_RADIO->POWER = 1;
  NRF_RADIO->TXPOWER = RADIO_TXPOWER_TXPOWER_0dBm << RADIO_TXPOWER_TXPOWER_Pos;
  NRF_RADIO->MODE = RADIO_MODE_MODE_Ble_1Mbit << RADIO_MODE_MODE_Pos;
  NRF_RADIO->PCNF0 = (1u << RADIO_PCNF0_S0LEN_Pos) | (8u << RADIO_PCNF0_LFLEN_Pos);
  NRF_RADIO->PCNF1 = (37u << RADIO_PCNF1_MAXLEN_Pos) | (3u << RADIO_PCNF1_BALEN_Pos) | (1u << RADIO_PCNF1_WHITEEN_Pos);
  NRF_RADIO->BASE0 = 0x89BED600u; NRF_RADIO->PREFIX0 = 0x8Eu; NRF_RADIO->TXADDRESS = 0;   /* Advertising-Adresse 0x8E89BED6 */
  NRF_RADIO->CRCCNF = (RADIO_CRCCNF_LEN_Three << RADIO_CRCCNF_LEN_Pos) | (RADIO_CRCCNF_SKIPADDR_Skip << RADIO_CRCCNF_SKIPADDR_Pos);
  NRF_RADIO->CRCPOLY = 0x00065Bu;
  NRF_RADIO->SHORTS = RADIO_SHORTS_READY_START_Msk | RADIO_SHORTS_END_DISABLE_Msk;
  NRF_RADIO->INTENSET = RADIO_INTENSET_DISABLED_Msk;
}

static void advertise(void) {
  static const uint8_t ch[3][2] = { { 37, 2 }, { 38, 26 }, { 39, 80 } };   /* Kanal, Frequenz 2400 + x MHz */
  ev_hfclk = 0; NRF_CLOCK->TASKS_HFCLKSTART = 1;
  while (!ev_hfclk) __WFE();
  radio_init();
  for (int i = 0; i < 3; i++) {
    NRF_RADIO->PACKETPTR = (uint32_t)pdu;
    NRF_RADIO->FREQUENCY = ch[i][1]; NRF_RADIO->DATAWHITEIV = ch[i][0]; NRF_RADIO->CRCINIT = 0x555555u;
    ev_radio = 0; NRF_RADIO->TASKS_TXEN = 1;
    while (!ev_radio) __WFE();
  }
  NRF_RADIO->POWER = 0;
  NRF_CLOCK->TASKS_HFCLKSTOP = 1;
}

int main(void) {
  uint32_t id = NRF_FICR->DEVICEID[0] ^ NRF_FICR->DEVICEID[1];
  uint32_t a0 = NRF_FICR->DEVICEADDR[0], a1 = NRF_FICR->DEVICEADDR[1];
  rnd = id | 1u;

  /* Paket: ADV_NONCONN_IND, zufällige statische Adresse */
  uint8_t *p = pdu; uint8_t *batt, *moves, *flags;
  *p++ = 0x42; *p++ = 0;                                         /* Typ 2, TxAdd = 1; Länge folgt */
  for (int i = 0; i < 4; i++) *p++ = (uint8_t)(a0 >> (8 * i));
  *p++ = (uint8_t)a1; *p++ = (uint8_t)(a1 >> 8) | 0xC0;
  *p++ = 2; *p++ = 0x01; *p++ = 0x04;                            /* Flags: nur BLE, nicht auffindbar/verbindbar */
  *p++ = 14; *p++ = 0xFF; *p++ = 0xFF; *p++ = 0xFF;
  *p++ = 'D'; *p++ = 'R'; *p++ = 1;
  for (int i = 3; i >= 0; i--) *p++ = (uint8_t)(id >> (8 * i));
  batt = p; *p++ = 0; moves = p; *p++ = 0; *p++ = 0; flags = p; *p++ = 0;
  pdu[1] = (uint8_t)(p - pdu - 2);

  NRF_POWER->TASKS_LOWPWR = 1;
  NRF_CLOCK->INTENSET = CLOCK_INTENSET_HFCLKSTARTED_Msk;
  NRF_CLOCK->LFCLKSRC = CLOCK_LFCLKSRC_SRC_RC << CLOCK_LFCLKSRC_SRC_Pos;
  NRF_CLOCK->EVENTS_LFCLKSTARTED = 0; NRF_CLOCK->TASKS_LFCLKSTART = 1;
  while (!NRF_CLOCK->EVENTS_LFCLKSTARTED) {}
  NRF_RTC1->PRESCALER = 32; NRF_RTC1->INTENSET = RTC_INTENSET_COMPARE0_Msk; NRF_RTC1->EVTENSET = RTC_EVTENSET_COMPARE0_Msk;
  NRF_RTC1->TASKS_CLEAR = 1; NRF_RTC1->TASKS_START = 1;
  NRF_GPIOTE->EVENTS_PORT = 0; NRF_GPIOTE->INTENSET = GPIOTE_INTENSET_PORT_Msk;
  NVIC_EnableIRQ(POWER_CLOCK_IRQn); NVIC_EnableIRQ(RADIO_IRQn); NVIC_EnableIRQ(RTC1_IRQn); NVIC_EnableIRQ(GPIOTE_IRQn);

  uint32_t t_move = 0, t_batt = 0, t_sense = now(); int moving = 0, sensing = 0; uint16_t cnt = 0;
  battery(batt);

  for (;;) {
    uint32_t t0 = now();
    if (ev_motion) {
      ev_motion = 0; sensing = 0; t_sense = t0; t_move = t0;
      if (!moving) { moving = 1; cnt++; }
    }
    if (moving && since(t_move) > MOVE_HOLD_MS) moving = 0;
    if (!sensing && since(t_sense) >= DEBOUNCE_MS) { sensing = 1; motion_sense(1); }
    if (since(t_batt) > BATT_EVERY_MS) { t_batt = t0; battery(batt); }
    moves[0] = (uint8_t)cnt; moves[1] = (uint8_t)(cnt >> 8); flags[0] = moving ? 1 : 0;
    advertise();
    rnd = rnd * 1664525u + 1013904223u;                          /* 0 bis 15 ms Zufall, damit Tags nicht dauerhaft gleichzeitig senden */
    uint32_t iv = (moving ? MOVE_MS : IDLE_MS) + (rnd >> 28);
    if (!sensing) iv = MOVE_MS + (rnd >> 28);
    sleep_until(t0, iv, !moving);
  }
}

/* ---- Start: Vektortabelle und Speicher vorbereiten ---- */
extern uint32_t _etext, _sdata, _edata, _sbss, _ebss, _estack;
void SystemInit(void);
void Default_Handler(void) { NVIC_SystemReset(); }
void Reset_Handler(void) {
  uint32_t *s = &_etext, *d = &_sdata;
  while (d < &_edata) *d++ = *s++;
  for (d = &_sbss; d < &_ebss;) *d++ = 0;
  SystemInit(); main();
  for (;;) {}
}
#define DH Default_Handler
__attribute__((section(".isr_vector"), used)) void (*const vectors[16 + 39])(void) = {
  (void (*)(void))(&_estack), Reset_Handler, DH, DH, DH, DH, DH, 0, 0, 0, 0, DH, DH, 0, DH, DH,
  [16 + POWER_CLOCK_IRQn] = POWER_CLOCK_IRQHandler, [16 + RADIO_IRQn] = RADIO_IRQHandler,
  [16 + GPIOTE_IRQn] = GPIOTE_IRQHandler, [16 + RTC1_IRQn] = RTC1_IRQHandler,
};
