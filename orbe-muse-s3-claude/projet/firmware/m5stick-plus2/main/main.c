// Standalone Orbe that talks (ORBE V2 babble). No network, microphone, NVS or flash writes.
#include <assert.h>
#include "esp_psram.h"
#include "esp_memory_utils.h"
#include "muse_pixel.c"
#include "esp_heap_caps.h"
#include "orbe_talk.h"
enum { W=135, H=240, ROWS=12 };
static EXT_RAM_BSS_ATTR uint16_t screen[H][W];
#ifndef ORB_EMULATOR
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_lcd_io_spi.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_st7789.h"
#include "freertos/semphr.h"
static esp_lcd_panel_handle_t panel;
static DMA_ATTR uint16_t block[ROWS*W];
static SemaphoreHandle_t ready;
static bool sent(esp_lcd_panel_io_handle_t io,esp_lcd_panel_io_event_data_t *evt,void *arg) {
    BaseType_t higher=pdFALSE;
    xSemaphoreGiveFromISR(ready,&higher);
    return higher==pdTRUE;
}
static void lcd_start(void) {
    gpio_config_t outputs={.pin_bit_mask=(1ULL<<4)|(1ULL<<27),.mode=GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&outputs));
    ESP_ERROR_CHECK(gpio_set_level(4,1));
    ESP_ERROR_CHECK(gpio_set_level(27,0));
    gpio_config_t inputs_cfg={.pin_bit_mask=(1ULL<<37)|(1ULL<<39)|(1ULL<<35),.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&inputs_cfg));
    ready=xSemaphoreCreateBinary();
    assert(ready);
    spi_bus_config_t bus={.mosi_io_num=15,.sclk_io_num=13,.miso_io_num=-1,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=sizeof(block)};
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST,&bus,SPI_DMA_CH_AUTO));
    esp_lcd_panel_io_handle_t io;
    esp_lcd_panel_io_spi_config_t cfg={.cs_gpio_num=5,.dc_gpio_num=14,.pclk_hz=40000000,
        .trans_queue_depth=2,.lcd_cmd_bits=8,.lcd_param_bits=8,.on_color_trans_done=sent};
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(SPI2_HOST,&cfg,&io));
    esp_lcd_panel_dev_config_t dev={.reset_gpio_num=12,.rgb_ele_order=LCD_RGB_ELEMENT_ORDER_RGB,.bits_per_pixel=16};
    ESP_ERROR_CHECK(esp_lcd_new_panel_st7789(io,&dev,&panel));
    ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_invert_color(panel,true));
    ESP_ERROR_CHECK(esp_lcd_panel_set_gap(panel,52,40));
    ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel,true));
}
static void display(void) {
    for(int y=0;y<H;y+=ROWS) {
        for(int i=0;i<ROWS*W;i++) block[i]=__builtin_bswap16(screen[y+i/W][i%W]);
        ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(panel,0,y,W,y+ROWS,block));
        ESP_ERROR_CHECK(xSemaphoreTake(ready,pdMS_TO_TICKS(500))==pdTRUE?ESP_OK:ESP_ERR_TIMEOUT);
    }
    gpio_set_level(27,1);
}
#endif
static talk_t talk;
static void draw_text(bool cursor) {
    int start[32],len[32],n=talk_wrap(&talk,start,len,32);
    int first=n>TALK_LINES?n-TALK_LINES:0;
    for(int l=first;l<n;l++) for(int k=0;k<=len[l];k++) {
        uint8_t g[5]={0x80,0x80,0x80,0x80,0x80};   /* cursor after the last character */
        if(k<len[l]) talk_glyph(talk.text[start[l]+k],g);
        else if(!cursor || l!=n-1) break;
        int y=2+8*(l-first),x=1+6*k;
        for(int c=0;c<5 && x+c<W;c++) for(int b=0;b<8;b++)
            if(g[c]>>b&1) screen[y+b][x+c]=0xffde;
    }
}
static void draw_status(bool digits_on) {
    static const uint8_t digits[3][5]={{7,5,5,5,7},{2,6,2,2,7},{7,1,7,4,7}};
    for(int j=0;digits_on && j<3;j++) for(int y=0;y<15;y++) for(int x=0;x<9;x++)
        if(digits[j?0:view.n/100][y/3] & (4>>(x/3)))
            screen[16+y][50+j*13+x]=0xbfff;
    for(int f=0;f<11;f++) {
        int height=2+(int)(66*view.rates[f]);
        for(int k=0;k<height;k++) for(int x=0;x<7;x++)
            screen[221-k][9+11*f+x]=rgb565(orb_rgb[f],k<2?.4f:1);
    }
}
void app_main(void) {
#ifndef ORB_EMULATOR
    lcd_start();
#endif
    assert(esp_psram_is_initialized() && esp_ptr_external_ram(&brain) && esp_ptr_external_ram(screen));
    ESP_LOGI("stick","PSRAM=%u screen=%dx%d",(unsigned)esp_psram_get_size(),W,H);
    muse_pixel_set_size(W);
    talk.ctx=heap_caps_aligned_alloc(ov_align(),ov_size(),MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
    assert(talk.ctx);
    static const char *const prompts[]={"Il était une fois","Le petit chat","Lucie","La nuit",
        "Le soleil","Un jour","Elle","Le chat"};
    int status=1,prior=0,prior_a=0,quiet=200,shown=0;
    unsigned rng=7201, growth=0, phrases=0;
    int64_t step_sum=0,step_max=0;
    for(unsigned t=0;;t++) {
        TickType_t start=xTaskGetTickCount();
#ifdef ORB_EMULATOR
        int a=t%73==0,b=(t%120)==70;
#else
        int a=!gpio_get_level(37),b=!gpio_get_level(39);
#endif
        if(b && !prior) status=!status;
        prior=b;
        rng=rng*1664525u+1013904223u;
        /* Button A (or 30 s of quiet) starts a phrase. The spiking cells pick the opening
           (most active cell) and the temperature (mean activity); the model never sees them. */
        if(!talk.active && ((a && !prior_a) || ++quiet>=300)) {
            int best=rng%8;
            float mean=0;
            if(view.n) {
                best=0;
                for(int f=0;f<11;f++) { mean+=view.rates[f]/11; if(view.rates[f]>view.rates[best]) best=f; }
            }
            int64_t t0=esp_timer_get_time();
            talk_start(&talk,prompts[best%8],.55f+.45f*mean,rng^(view.n<<16)^t);
            step_max=esp_timer_get_time()-t0;   /* prompt feed, up to 16 steps */
            step_sum=0;
            quiet=0; shown=0; phrases++;
        }
        prior_a=a;
        int spoke=0;
        if(talk.active) {
            int64_t t0=esp_timer_get_time();
            spoke=talk_tick(&talk);
            int64_t dt=esp_timer_get_time()-t0;
            step_sum+=dt;
            if(dt>step_max) step_max=dt;
            if(!talk.active)
                ESP_LOGI("talk","phrase=%u T=%.2f tokens=%d chars=%d step avg=%lld us max=%lld us: %s",
                    phrases,talk.temp,talk.tokens,talk.len,step_sum/(talk.tokens?talk.tokens:1),step_max,talk.raw);
        } else if(talk.len && ++shown>=80) talk.len=0;   /* text stays 8 s */
        int phase=(t/40)%4;
        muse_pose_t p={.mode=(muse_mode_t)(talk.active?MUSE_MODE_SPEAKING:MUSE_MODE_IDLE+phase),.t=t*.1f,
            .level=talk.active?(spoke?.4f+.6f*(rng>>8)*(1.f/16777216):.05f)
                              :(rng>>8)*(1.f/16777216)*(phase%2?1:.03f),
            .happy=a,.working=!talk.active && phase==2};
        muse_pixel_render(&p);
        memset(screen,0,sizeof(screen));
        muse_pixel_scale(&screen[52][0],W,0,W-1,0,W-1);
        if(status && view.n) draw_status(!talk.len);
        if(talk.len) draw_text(talk.active && (t&4));
        growth+=view.pulse==8;
#ifndef ORB_EMULATOR
        display();
#endif
        if(t%32==0) ESP_LOGI("stick","demo frame=%u n=%u status=%d growth=%u",t,view.n,status,growth);
        if(t==64) {
            unsigned lit=0;
            for(int y=52;y<187;y++) for(int x=0;x<W;x++) lit+=screen[y][x]!=0;
            assert(view.n>=100 && lit>100);
            ESP_LOGI("stick","ORB_STICK_PASS lit=%u n=%u",lit,view.n);
        }
        vTaskDelayUntil(&start,pdMS_TO_TICKS(100));
    }
}
