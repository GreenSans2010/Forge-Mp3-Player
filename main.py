import asyncio
from pathlib import Path
import flet as ft
import flet_audio as fta
import flet_permission_handler as fph
from files import list_dir_fale, scan_fales


# читаем логотип из assets, если файла нет — пустые байты
def imeg() -> bytes:
    base_dir = Path(__file__).resolve().parent
    asset_path = base_dir / "assets" / "forge.png"
    if asset_path.exists():
        return asset_path.read_bytes()
    return b""


async def main(page: ft.Page):
    page.title = "Forge Mp3 Player"
    page.window.height = 600
    page.window.width = 400
    page.padding = 20

    AUDIO_EXTS = (".mp3", ".wav", ".ogg", ".flac", ".m4a")
    DEFAULT_MUSIC_DIR = "/storage/emulated/0/Music"

    # сервисы flet
    dir_picker = ft.FilePicker()
    page.services.append(dir_picker)

    ph = fph.PermissionHandler()
    page.services.append(ph)

    items_view = ft.ListView(
        expand=True,
        spacing=5,
    )

    # состояние плеера
    current_files: list[Path] = []
    current_index: int = -1
    dragging = False

    # всё время в мс, чтобы не плясать с разными типами
    def to_ms(val) -> int:
        if isinstance(val, (int, float)):
            return int(val)
        if hasattr(val, "in_milliseconds"):
            return int(val.in_milliseconds)
        if hasattr(val, "milliseconds"):
            return int(val.milliseconds)
        return 0

    def fmt(val):
        ms = to_ms(val)
        m, s = divmod(ms // 1000, 60)
        return f"{m:02d}:{s:02d}"

    # трек загрузился — ставим максимум слайдера
    async def on_duration(e):
        dur_ms = to_ms(e.duration)
        progress_slider.max = max(dur_ms, 1)
        minutes.value = fmt(dur_ms)
        page.update()

    # позиция меняется — двигаем ползунок (если юзер сам не тащит)
    async def on_position(e):
        if dragging:
            return
        progress_slider.value = min(e.position, progress_slider.max)
        minutes_pass.value = fmt(e.position)
        page.update()

    def drag_start(e):
        nonlocal dragging
        dragging = True

    # пока тащим — просто показываем время
    def on_slide(e):
        minutes_pass.value = fmt(e.control.value)
        minutes_pass.update()

    # отпустили — сикаем
    async def drag_end(e):
        nonlocal dragging
        dragging = False
        if audio.src:
            await audio.seek(ft.Duration(milliseconds=int(e.control.value)))

    audio = fta.Audio(
        on_duration_change=on_duration,
        on_position_change=on_position,
    )
    page.services.append(audio)

    # врубаем трек по индексу
    async def play_track(index: int):
        nonlocal current_index
        if not current_files or not (0 <= index < len(current_files)):
            return

        current_index = index
        track = current_files[current_index]

        name_treck.value = track.stem
        progress_slider.value = 0
        minutes_pass.value = "00:00"

        # кнопка сразу становится "пауза"
        play_peuse_treck.data = True
        play_peuse_treck.icon = ft.Icons.PAUSE
        play_peuse_treck.icon_size = 70
        page.update()

        try:
            audio.src = str(track)
            audio.update()
            await asyncio.sleep(0.1)  # даём flet'у подхватить src
            await audio.play()
        except Exception as ex:
            name_treck.value = f"Ошибка: {ex}"
            page.update()

    # тыкнули по треку в списке — играем и прыгаем на вкладку плеера
    async def on_row_click(e: ft.ControlEvent):
        chosen_file = e.control.data
        if chosen_file in current_files:
            idx = current_files.index(chosen_file)
            mysic_con.visible = True
            mysic_failes.visible = False
            mysic_sittengs.visible = False
            page.navigation_bar.selected_index = 0
            await play_track(idx)

    async def on_play_peuse_treck(e):
        if current_index == -1:
            if current_files:
                await play_track(0)
            return

        is_playing = not bool(e.control.data)
        e.control.data = is_playing

        if is_playing:
            e.control.icon = ft.Icons.PAUSE
            e.control.icon_size = 70
            await audio.resume()
        else:
            e.control.icon = ft.Icons.PLAY_ARROW
            e.control.icon_size = 40
            await audio.pause()

        e.control.update()

    # листаем по кругу
    async def on_next_track(e):
        if current_files:
            next_idx = (current_index + 1) % len(current_files)
            await play_track(next_idx)

    async def on_prev_track(e):
        if current_files:
            prev_idx = (current_index - 1) % len(current_files)
            await play_track(prev_idx)

    async def set_theme(e):
        mode = e.control.data
        page.theme_mode = (
            ft.ThemeMode.DARK if mode == "dark" else ft.ThemeMode.LIGHT
        )
        mark_active(mode)
        await ft.SharedPreferences().set("theme", mode)
        page.update()

    # подсветка активной кнопки темы
    def mark_active(mode):
        dark.bgcolor = ft.Colors.PRIMARY_CONTAINER if mode == "dark" else None
        light.bgcolor = ft.Colors.PRIMARY_CONTAINER if mode == "light" else None

    # перерисовать список треков
    def update_files_list(files: list[Path]):
        nonlocal current_files
        current_files = files
        items_view.controls.clear()
        for file_item in current_files:
            items_view.controls.append(
                ft.ListTile(
                    title=ft.Text(file_item.stem),
                    leading=ft.Icon(ft.Icons.MUSIC_NOTE),
                    data=file_item,
                    on_click=on_row_click,
                )
            )

    # на андроиде без этого не почитаем музыку
    async def request_android_permissions():
        try:
            await ph.request(fph.Permission.AUDIO)
            await ph.request(fph.Permission.STORAGE)
        except Exception as ex:
            print("Разрешения не требуются или ошибка:", ex)

    async def select_folder_click(e):
        await request_android_permissions()
        folder_path, foud_files = await list_dir_fale(dir_picker, AUDIO_EXTS)
        if folder_path:
            update_files_list(foud_files)
        page.update()

    # переключение вкладок снизу
    def check(e):
        selected = e.control.selected_index
        mysic_con.visible = selected == 0
        mysic_failes.visible = selected == 1
        mysic_sittengs.visible = selected == 2
        page.update()

    size = min((page.width or 540) - 50, 540)

    img_mysic = ft.Image(
        src=imeg(),
        width=size,
        height=size,
        border_radius=10,
        fit=ft.BoxFit.CONTAIN,
    )

    img_settings = ft.Image(
        src=imeg(),
        width=size,
        height=size,
        border_radius=10,
        fit=ft.BoxFit.CONTAIN,
    )

    progress_slider = ft.Slider(
        min=0,
        max=100,
        value=0,
        on_change_start=drag_start,
        on_change=on_slide,
        on_change_end=drag_end,
    )

    name_treck = ft.Text(
        value="?",
        size=28,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )

    previous_treck = ft.IconButton(
        icon=ft.Icons.SKIP_PREVIOUS,
        icon_size=40,
        height=70,
        width=70,
        on_click=on_prev_track,
    )

    play_peuse_treck = ft.IconButton(
        icon=ft.Icons.PLAY_ARROW,
        icon_size=40,
        height=70,
        width=70,
        style=ft.ButtonStyle(padding=0),
        on_click=on_play_peuse_treck,
    )

    next_treck = ft.IconButton(
        icon=ft.Icons.SKIP_NEXT,
        icon_size=40,
        height=70,
        width=70,
        on_click=on_next_track,
    )

    minutes_pass = ft.Text(value="00:00")
    minutes = ft.Text(value="00:00")

    # вкладка плеера
    mysic_con = ft.Container(
        expand=True,
        padding=5,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
            controls=[
                ft.Container(height=40),
                img_mysic,
                name_treck,
                progress_slider,
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        minutes_pass,
                        ft.Container(expand=True),
                        minutes,
                    ],
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        previous_treck,
                        play_peuse_treck,
                        next_treck,
                    ],
                ),
            ],
        ),
    )

    pick_btn = ft.Button(
        content="Выбрать папку",
        on_click=select_folder_click,
    )

    # вкладка со списком треков
    mysic_failes = ft.Container(
        expand=True,
        visible=False,
        padding=5,
        content=ft.Column(
            controls=[
                items_view,
            ]
        ),
    )

    dark = ft.Button(
        icon=ft.Icons.DARK_MODE,
        content="Dark",
        data="dark",
        height=100,
        width=150,
        style=ft.ButtonStyle(
            shape=ft.ContinuousRectangleBorder(radius=20),
            text_style=ft.TextStyle(size=24),
            icon_size=36,
        ),
        on_click=set_theme,
    )

    light = ft.Button(
        icon=ft.Icons.LIGHT_MODE,
        content="Light",
        data="light",
        height=100,
        width=150,
        style=ft.ButtonStyle(
            shape=ft.ContinuousRectangleBorder(radius=20),
            text_style=ft.TextStyle(size=24),
            icon_size=36,
        ),
        on_click=set_theme,
    )

    # вкладка настроек
    mysic_sittengs = ft.Container(
        expand=True,
        visible=False,
        padding=5,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(height=30),
                img_settings,
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        dark,
                        ft.Container(width=20),
                        light,
                    ],
                ),
            ],
        ),
    )

    page.navigation_bar = ft.NavigationBar(
        on_change=check,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.MY_LIBRARY_MUSIC_SHARP),
            ft.NavigationBarDestination(icon=ft.Icons.FOLDER),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS),
        ],
    )
    page.add(
        mysic_con,
        mysic_failes,
        mysic_sittengs,
    )

    # достаём сохранённую тему
    saved = await ft.SharedPreferences().get("theme") or "light"
    page.theme_mode = (
        ft.ThemeMode.DARK if saved == "dark" else ft.ThemeMode.LIGHT
    )
    mark_active(saved)
    page.update()

    # сразу пробуем подтянуть музыку из стандартной папки
    await request_android_permissions()
    initial_files = scan_fales(DEFAULT_MUSIC_DIR, AUDIO_EXTS)
    if initial_files:
        update_files_list(initial_files)
        page.update()


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")