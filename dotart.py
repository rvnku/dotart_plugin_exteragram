from base_plugin import BasePlugin, HookResult, HookStrategy
from ui.settings import Header, Input, Switch, Selector, Divider
from ui.alert import AlertDialogBuilder
from ui.bulletin import BulletinHelper
from client_utils import get_last_fragment
from requests import get as request
from urllib.request import quote
from random import randrange
from bs4 import BeautifulSoup
from typing import Any, List

__id__ = 'dotart'
__name__ = 'dotart'
__description__ = 'Sends random dot art in your chat via .dotart command'
__author__ = '@rvnku_dev'
__version__ = '1.1.0'
__icon__ = 'rvnku_sticks/26'
__min_version__ = '12.2.0'

CHARACTERS = {
    *map(chr, range(0x2800, 0x2900)), # braille
    *map(chr, range(0x2580, 0x25B0)), # blocks
    *'⚪⚫❤⬛⬜💓💔💕💖💗💘💙💚💛💜💞💟🔴🔵🖤🟠🟡🟢🟣🟤🟥🟦🟧🟨🟩🟪🟫🤍🤎🧡🩷'
}

def is_picture(art: str) -> bool:
    if art.count('\n') < 2:
        return False
    if sum(1 for c in art if c in CHARACTERS) < 25:
        return False
    return True

def get_request(query: str) -> str:
    return quote(query.replace(' ', '-'))

def get_arts(query: str) -> list[str]:
    url = f'https://emojicombos.com/{get_request(query)}'
    response = request(url)
    soup = BeautifulSoup(response.text, 'html.parser')
    divs = soup.find_all(class_='emojis')
    return list(t for d in divs if is_picture(t := d.contents[0].text))

class DotartPlugin(BasePlugin):
    def on_plugin_load(self):
        self.add_on_send_message_hook()

    def _filter_arts(self, arts: list[str]) -> list[str]:
        if self.get_setting('width_limit_bool'):
            width = int(self.get_setting('width_limit'))
            if not self.get_setting('width_crop'):
                return list(a for a in arts
                    if all(len(line) < width for line in a.split('\n'))
                )
        return arts

    def _handle_art(self, art: str) -> str:
        if not self.get_setting('width_crop'):
            return art
        width = int(self.get_setting('width_limit'))
        side = self.get_setting('width_crop_side')

        def _crop_line(line: str) -> str:
            if side == 0:
                return line[:width]
            if side == 1:
                shift = (len(line)-width)//2
                return line[shift:width+shift]
            if side == 2:
                return line[-width:]

        cropped = list(_crop_line(line) for line in art.split('\n'))
        for i in (0, -1):
            while cropped[i].replace('⠀', ' ').isspace():
                del cropped[i]
        return '\n'.join(cropped)
 
    def _change_width_limit(self, new_value: str, cached_width_limit: str):
        if not new_value.isdigit() or not 10 <= int(new_value) <= 100:
            self.set_setting('width_limit', cached_width_limit, reload_settings=True)
            current_fragment = get_last_fragment()
            activity = current_fragment.getParentActivity()
            builder = AlertDialogBuilder(activity)
            builder.set_title('⚠️ Invalid number')
            builder.set_message('Number must be from 10 to 100')
            builder.set_positive_button('OK')
            builder.show()

    def on_send_message_hook(self, account: int, params: Any) -> HookResult:
        if not isinstance(params.message, str) or not params.message.startswith('.dotart'):
            return HookResult()
        try:
            query = params.message.split(' ', 1)[1]
            if arts := self._filter_arts(get_arts(query)):
                number = randrange(len(arts))
                params.message = self._handle_art(arts[number])
            else:
                params.message = 'No art found v_v'
            return HookResult(strategy=HookStrategy.MODIFY, params=params)
        except Exception as e:
            BulletinHelper.show_error(f'Error was occured: {e.__class__.__name__}: {e}')

    def create_settings(self) -> List[Any]:
        settings = [
            Header(text='General Settings'),
            Switch(
                key='width_limit_bool',
                text='Width Limit',
                default=False
            )
        ]
        if self.get_setting('width_limit_bool'):
            cached_width_limit = self.get_setting('width_limit', 20)
            settings.append(Switch(
                key='width_crop',
                text='Crop art in width',
                default=True,
                subtext='Disabling it means that unsuitable art will not be sent at all'
            ))
            if self.get_setting('width_crop'):
                settings.append(Selector(
                    key='width_crop_side',
                    text='Side of crop',
                    default=1,
                    items=['Left', 'Center', 'Right']
                ))
            settings.append(Input(
                key='width_limit',
                text='Limit of characters in width',
                default=20,
                on_change=lambda new_value: \
                    self._change_width_limit(new_value, cached_width_limit)
            ))
        settings.append(Divider(text='Limit the width of the arts so that they are displayed correctly in the message'))
        return settings

