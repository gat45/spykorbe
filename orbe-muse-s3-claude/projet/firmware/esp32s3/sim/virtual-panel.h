// Simulation only. The real LVGL adapter and Muse band sender own the transfers.
#include "esp_lcd_panel_interface.h"
#include "esp_lcd_panel_io_interface.h"
#include "esp_attr.h"
#include "esp_timer.h"
#include <string.h>
static uint32_t virtual_ms(void) { return (uint32_t)(esp_timer_get_time()/1000); }
static EXT_RAM_BSS_ATTR uint16_t virtual_lcd[502][410];
static esp_lcd_panel_io_callbacks_t callbacks;
static void *cookie;
static esp_err_t attach_panel(esp_lcd_panel_io_t *io,const esp_lcd_panel_io_callbacks_t *cb,void *arg) {
    callbacks=*cb;
    cookie=arg;
    return ESP_OK;
}
static esp_err_t panel_cmd(esp_lcd_panel_io_t *io,int cmd,const void *param,size_t len) {
    return ESP_OK;
}
static esp_lcd_panel_io_t virtual_io={.register_event_callbacks=attach_panel,.tx_param=panel_cmd};
static esp_err_t transmit(esp_lcd_panel_t *p,int x,int y,int end,int bottom,const void *buf) {
    static unsigned chunks;
    if(x<0 || y<0 || end>410 || bottom>502 || end<=x || bottom<=y ||
       ((x|y|end|bottom)&1) || (end-x)*(bottom-y)>410*8 || !callbacks.on_color_trans_done)
        return ESP_ERR_INVALID_ARG;
    for(int row=y;row<bottom;row++)
        memcpy(virtual_lcd[row]+x,(const uint16_t *)buf+(row-y)*(end-x),2*(end-x));
    if((++chunks&63)==0) ESP_LOGI("orb_panel","chunks=%u last=%dx%d",chunks,end-x,bottom-y);
    esp_lcd_panel_io_event_data_t data={};
    callbacks.on_color_trans_done(&virtual_io,&data,cookie);
    return ESP_OK;
}
static esp_lcd_panel_t virtual_panel={.draw_bitmap=transmit};
static void no_touch(lv_indev_t *dev,lv_indev_data_t *data) { data->state=LV_INDEV_STATE_RELEASED; }
