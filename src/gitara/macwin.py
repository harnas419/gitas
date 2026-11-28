"""Okno jak w zwykłej aplikacji macOS (przez PyObjC).

OpenCV tworzy okno z ograniczonymi przyciskami, a schowane do Docka okno wyglądało
dla programu jak zamknięte (aplikacja się wyłączała). Tutaj:
  - czerwony przycisk zamyka aplikację, żółty chowa okno do Docka (aplikacja działa dalej),
    zielony włącza pełny ekran,
  - menu na górze ekranu: „O programie", „Ukryj" (⌘H), „Zakończ" (⌘Q),
    „Okno → Minimalizuj" (⌘M) i „Pełny ekran" (⌃⌘F).
Do tego FastDisplay: szybkie (oszczędne dla baterii) wyświetlanie klatek przez kartę
graficzną zamiast cv2.imshow, które na ekranie Retina zjadało ~40 ms procesora na klatkę.
Gdy PyObjC nie jest dostępne, wszystko działa jak dawniej (tylko bez tych dodatków).
"""

from __future__ import annotations

import ctypes

try:
    import AppKit
    import objc
    from Foundation import NSObject

    _OK = True
except Exception:  # pragma: no cover
    _OK = False


if _OK:
    class _MenuTarget(NSObject):
        quit_requested = False
        chosen_level = None                # wybrany w menu „Poziom" (odbiera pętla programu)

        def quitApp_(self, sender):  # noqa: N802 (nazwa wymagana przez Cocoa)
            _MenuTarget.quit_requested = True

        def chooseLevel_(self, sender):  # noqa: N802
            _MenuTarget.chosen_level = int(sender.tag())


if _OK:
    class GitasPassThroughView(AppKit.NSView):
        """Przezroczysta dla myszy warstwa z obrazem – kliknięcia trafiają do okna OpenCV."""

        def hitTest_(self, point):  # noqa: N802
            return None

        def isOpaque(self):  # noqa: N802
            return True


class FastDisplay:
    """Wyświetla klatki (BGR, uint8) przez Core Animation + IOSurface.

    Piksele kopiujemy prosto do pamięci, którą czyta karta graficzna (bez pośrednich kopii
    i bez przeliczania kolorów), dwa bufory na zmianę. Myszą nadal zajmuje się OpenCV
    (pod spodem), dlatego przy zmianie rozmiaru klatki raz wołamy też cv2.imshow."""

    def __init__(self):
        self.ok = False
        self._layer = None
        self._surfs: list = []
        self._i = 0
        self._size: tuple[int, int] | None = None

    def attach(self, window) -> bool:
        if not _OK or window is None:
            return False
        try:
            import Quartz

            self._Q = Quartz
            io = ctypes.CDLL("/System/Library/Frameworks/IOSurface.framework/IOSurface")
            vp = ctypes.c_void_p
            io.IOSurfaceCreate.restype, io.IOSurfaceCreate.argtypes = vp, [vp]
            io.IOSurfaceGetBaseAddress.restype, io.IOSurfaceGetBaseAddress.argtypes = vp, [vp]
            io.IOSurfaceGetBytesPerRow.restype = ctypes.c_size_t
            io.IOSurfaceGetBytesPerRow.argtypes = [vp]
            io.IOSurfaceLock.argtypes = [vp, ctypes.c_uint32, vp]
            io.IOSurfaceUnlock.argtypes = [vp, ctypes.c_uint32, vp]
            self._io = io
            cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            cf.CFRelease.argtypes = [vp]
            self._cf = cf
            cv = window.contentView()
            view = GitasPassThroughView.alloc().initWithFrame_(cv.bounds())
            view.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
            view.setWantsLayer_(True)
            layer = view.layer()
            layer.setContentsGravity_(Quartz.kCAGravityResize)   # jak OpenCV: na całe okno
            layer.setOpaque_(True)
            cv.addSubview_(view)
            self._view, self._layer = view, layer
            self.ok = True
        except Exception as e:  # pragma: no cover – wtedy zostaje zwykłe cv2.imshow
            print(f"  (szybkie wyświetlanie niedostępne: {e})")
            self.ok = False
        return self.ok

    def _make_surfaces(self, w: int, h: int) -> None:
        props = AppKit.NSDictionary.dictionaryWithDictionary_({
            "IOSurfaceWidth": w, "IOSurfaceHeight": h, "IOSurfaceBytesPerElement": 4,
            "IOSurfacePixelFormat": 0x42475241,                  # 'BGRA'
        })
        surfs = []
        for _ in range(2):
            ptr = self._io.IOSurfaceCreate(objc.pyobjc_id(props))
            if not ptr:
                raise RuntimeError("IOSurfaceCreate")
            obj = objc.objc_object(c_void_p=ptr)                 # Python trzyma referencję
            self._cf.CFRelease(ptr)
            surfs.append((ptr, self._io.IOSurfaceGetBytesPerRow(ptr), obj))
        self._surfs, self._size = surfs, (w, h)

    def show(self, frame) -> bool:
        """Zwraca False, gdy trzeba użyć cv2.imshow (np. nie udało się)."""
        if not self.ok:
            return False
        import cv2
        import numpy as np

        h, w = frame.shape[:2]
        try:
            if self._size != (w, h):
                self._make_surfaces(w, h)
            ptr, bpr, obj = self._surfs[self._i]
            self._i ^= 1
            self._io.IOSurfaceLock(ptr, 0, None)
            try:
                base = self._io.IOSurfaceGetBaseAddress(ptr)
                buf = (ctypes.c_uint8 * (bpr * h)).from_address(base)
                dst = np.ctypeslib.as_array(buf).reshape(h, bpr)[:, :w * 4].reshape(h, w, 4)
                if dst.flags.c_contiguous:
                    cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA, dst=dst)
                else:
                    dst[:, :, :3] = frame
                    dst[:, :, 3] = 255
            finally:
                self._io.IOSurfaceUnlock(ptr, 0, None)
            Q = self._Q
            Q.CATransaction.begin()
            Q.CATransaction.setDisableActions_(True)
            self._layer.setContents_(obj)
            Q.CATransaction.commit()
            return True
        except Exception as e:  # pragma: no cover
            print(f"  (szybkie wyświetlanie wyłączone: {e})")
            self.ok = False
            try:
                self._view.removeFromSuperview()
            except Exception:
                pass
            return False


class MacWindow:
    def __init__(self, title: str, app_name: str):
        self.title = title
        self.app_name = app_name
        self.window = None
        self._target = None
        self.level_titles: list[str] = []      # menu „Poziom" (ustaw przed setup())
        self.level_current = 0
        self._level_items: list = []
        self._level_shown = -1

    @property
    def available(self) -> bool:
        return _OK

    def setup(self) -> bool:
        """Wywołaj po pierwszym cv2.imshow – wtedy okno już istnieje."""
        if not _OK:
            return False
        app = AppKit.NSApplication.sharedApplication()
        for w in app.windows():
            if str(w.title()) == self.title:
                self.window = w
                break
        if self.window is None:
            return False
        w = self.window
        mask = (AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable
                | AppKit.NSWindowStyleMaskMiniaturizable | AppKit.NSWindowStyleMaskResizable)
        w.setStyleMask_(w.styleMask() | mask)
        w.setReleasedWhenClosed_(False)        # zamknięcie nie niszczy okna pod OpenCV
        w.setCollectionBehavior_(w.collectionBehavior()
                                 | AppKit.NSWindowCollectionBehaviorFullScreenPrimary)
        for kind in (AppKit.NSWindowCloseButton, AppKit.NSWindowMiniaturizeButton,
                     AppKit.NSWindowZoomButton):
            b = w.standardWindowButton_(kind)
            if b is not None:
                b.setEnabled_(True)
        self._build_menu(app)
        app.activateIgnoringOtherApps_(True)
        return True

    def _build_menu(self, app) -> None:
        self._target = _MenuTarget.alloc().init()
        name = self.app_name
        main = AppKit.NSMenu.alloc().initWithTitle_("")

        app_item = AppKit.NSMenuItem.alloc().init()
        main.addItem_(app_item)
        app_menu = AppKit.NSMenu.alloc().initWithTitle_(name)
        app_menu.addItemWithTitle_action_keyEquivalent_(
            f"O programie {name}", "orderFrontStandardAboutPanel:", "")
        app_menu.addItem_(AppKit.NSMenuItem.separatorItem())
        app_menu.addItemWithTitle_action_keyEquivalent_(f"Ukryj {name}", "hide:", "h")
        app_menu.addItem_(AppKit.NSMenuItem.separatorItem())
        quit_item = app_menu.addItemWithTitle_action_keyEquivalent_(
            f"Zakończ {name}", "quitApp:", "q")
        quit_item.setTarget_(self._target)
        app_item.setSubmenu_(app_menu)

        win_item = AppKit.NSMenuItem.alloc().init()
        main.addItem_(win_item)
        win_menu = AppKit.NSMenu.alloc().initWithTitle_("Okno")
        win_menu.addItemWithTitle_action_keyEquivalent_("Minimalizuj", "performMiniaturize:", "m")
        fs = win_menu.addItemWithTitle_action_keyEquivalent_("Pełny ekran", "toggleFullScreen:",
                                                             "f")
        fs.setKeyEquivalentModifierMask_(AppKit.NSEventModifierFlagControl
                                         | AppKit.NSEventModifierFlagCommand)
        win_item.setSubmenu_(win_menu)

        if self.level_titles:                  # „Poziom": Pierwsze kroki … Pro (⌘1–⌘4)
            lv_item = AppKit.NSMenuItem.alloc().init()
            main.addItem_(lv_item)
            lv_menu = AppKit.NSMenu.alloc().initWithTitle_("Poziom")
            self._level_items = []
            for i, title in enumerate(self.level_titles):
                it = lv_menu.addItemWithTitle_action_keyEquivalent_(title, "chooseLevel:",
                                                                    str(i + 1))
                it.setTarget_(self._target)
                it.setTag_(i)
                self._level_items.append(it)
            lv_item.setSubmenu_(lv_menu)
            self.show_level(self.level_current)

        app.setMainMenu_(main)
        app.setWindowsMenu_(win_menu)

    # --- przewijanie (gładzik dwoma palcami, kółko myszy)
    def install_scroll(self, callback, base_w: float, base_h: float) -> bool:
        """OpenCV nie przekazuje przewijania, więc łapiemy je z macOS.
        callback(x, y, dy) – x, y w punktach układu (base_w × base_h, jak kliknięcia),
        dy > 0 = przewiń treść w górę (palce w dół / kółko do siebie)."""
        if not _OK or self.window is None:
            return False
        win = self.window

        def handler(event):
            try:
                if event.window() is not None and event.window() != win:
                    return event
                cv = win.contentView()
                p = cv.convertPoint_fromView_(event.locationInWindow(), None)
                size = cv.frame().size
                if size.width <= 0 or size.height <= 0:
                    return event
                x = p.x / size.width * base_w
                y = (p.y if cv.isFlipped() else size.height - p.y) / size.height * base_h
                dy = float(event.scrollingDeltaY())
                if not event.hasPreciseScrollingDeltas():
                    dy *= 16.0                      # kółko myszy: „ząbki" → punkty
                if dy:
                    callback(x, y, dy)
            except Exception:
                pass
            return event

        self._scroll_handler = handler            # trzymamy referencję
        self._scroll_monitor = AppKit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            AppKit.NSEventMaskScrollWheel, handler)
        return True

    # --- skala ekranu
    @staticmethod
    def screen_scale() -> float:
        """Ile pikseli na punkt ma główny ekran (Retina = 2)."""
        if not _OK:
            return 1.0
        scr = AppKit.NSScreen.mainScreen()
        return float(scr.backingScaleFactor()) if scr is not None else 1.0

    def pixel_scale(self, base_w: float, base_h: float) -> float | None:
        """Skala, przy której obraz base_w×base_h punktów wypełnia okno 1:1 w pikselach."""
        w = self.window
        if w is None:
            return None
        size = w.contentView().frame().size
        bsf = float(w.backingScaleFactor())
        s = min(size.width / base_w, size.height / base_h) * bsf
        s = round(s * 4) / 4                      # co 0,25 – bez ciągłego przerysowywania
        return max(1.0, min(3.0, s))

    # --- stan okna
    def visible(self) -> bool:
        """Czy okno w ogóle widać (nie jest w Docku, ukryte ani całkiem zasłonięte)?
        Gdy nie widać – nie rysujemy (oszczędzamy baterię)."""
        w = self.window
        if w is None:
            return True
        if AppKit.NSApplication.sharedApplication().isHidden() or w.isMiniaturized():
            return False
        if not w.isVisible():
            return False
        return bool(w.occlusionState() & AppKit.NSWindowOcclusionStateVisible)

    def closed(self) -> bool:
        """Czerwony przycisk: okno niewidoczne i NIE schowane w Docku."""
        w = self.window
        if w is None:
            return False
        if AppKit.NSApplication.sharedApplication().isHidden():   # ⌘H – tylko ukryta
            return False
        return (not w.isVisible()) and (not w.isMiniaturized())

    def show_level(self, level: int) -> None:
        """Ptaszek przy wybranym trybie w menu „Poziom"."""
        if not _OK or level == self._level_shown:
            return
        for i, it in enumerate(self._level_items):
            it.setState_(AppKit.NSControlStateValueOn if i == level
                         else AppKit.NSControlStateValueOff)
        self._level_shown = level if self._level_items else -1

    def poll_level(self) -> int | None:
        """Tryb wybrany w menu od ostatniego sprawdzenia (albo None)."""
        if not _OK or _MenuTarget.chosen_level is None:
            return None
        lv, _MenuTarget.chosen_level = _MenuTarget.chosen_level, None
        return lv

    def quit_requested(self) -> bool:
        return _OK and _MenuTarget.quit_requested


def ask_text(title: str, message: str, default: str = "", ok: str = "Zapisz",
             _auto: tuple[str, bool] | None = None) -> str | None:
    """Okienko macOS z polem tekstowym (pełna klawiatura, polskie znaki, wklejanie).
    Zwraca wpisany tekst albo None (Anuluj / brak PyObjC). _auto – tylko do testów:
    (tekst, czy OK) – okienko samo się wypełni i zamknie."""
    if not _OK:
        return None
    try:
        app = AppKit.NSApplication.sharedApplication()
        alert = AppKit.NSAlert.alloc().init()
        alert.setMessageText_(title)
        alert.setInformativeText_(message)
        alert.addButtonWithTitle_(ok)
        alert.addButtonWithTitle_("Anuluj")
        field = AppKit.NSTextField.alloc().initWithFrame_(((0, 0), (320, 24)))
        field.setStringValue_(default)
        alert.setAccessoryView_(field)
        alert.window().setInitialFirstResponder_(field)
        if _auto is not None:
            text, accept = _auto

            def fire(_timer):
                field.setStringValue_(text)
                app.stopModalWithCode_(AppKit.NSAlertFirstButtonReturn if accept
                                       else AppKit.NSAlertSecondButtonReturn)
            timer = AppKit.NSTimer.timerWithTimeInterval_repeats_block_(0.2, False, fire)
            AppKit.NSRunLoop.currentRunLoop().addTimer_forMode_(timer,
                                                                AppKit.NSModalPanelRunLoopMode)
        app.activateIgnoringOtherApps_(True)
        res = alert.runModal()
        if res != AppKit.NSAlertFirstButtonReturn:
            return None
        return str(field.stringValue()).strip()
    except Exception as e:  # pragma: no cover
        print(f"  (okienko z nazwą niedostępne: {e})")
        return None
