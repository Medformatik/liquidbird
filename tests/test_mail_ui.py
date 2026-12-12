"""Rendered mail regressions in the installed Thunderbird, using synthetic data."""

from thunderbird_ui import ThunderbirdTestCase


MAIL = """
const win = Services.wm.getMostRecentWindow("mail:3pane");
const tabs = win?.document.getElementById("tabmail");
const pane = tabs?.currentTabInfo?.chromeBrowser?.contentWindow;
if (!pane?.gDBView?.rowCount) {
  return null;
}
const doc = pane.document;
const tree = pane.threadTree;
const message = pane.messageBrowser?.contentDocument;
const style = el => el.ownerDocument.defaultView.getComputedStyle(el);
const bounds = el => el.getBoundingClientRect();
"""


class MailIntegrationTest(ThunderbirdTestCase):
    def setUp(self) -> None:
        self.wait_for(MAIL + """
win.resizeTo(1440, 960);
Services.prefs.setIntPref("mail.uidensity", 1);
Services.prefs.setIntPref("mail.pane_config.dynamic", 2);
Services.prefs.setIntPref("mail.threadpane.listview", 0);
Services.prefs.setIntPref("mail.threadpane.cardsview.rowcount", 3);
tree.selectedIndex = 0;
return true;
""")

    def test_quick_filter_icons_and_search_prompts(self) -> None:
        for layout in (0, 2):
            with self.subTest(layout=layout):
                self.execute(MAIL + """
Services.prefs.setIntPref("mail.uidensity", 0);
Services.prefs.setIntPref("mail.pane_config.dynamic", arguments[0]);
Services.prefs.setIntPref("mail.threadpane.listview", arguments[0] == 0 ? 1 : 0);
if (doc.getElementById("quick-filter-bar").hidden) {
  doc.getElementById("threadPaneQuickFilterButton").click();
}
tree.focus();
""", layout)
                result = self.wait_for(MAIL + """
const ids = arguments[0] == 0
  ? ["qfb-sticky", "qfb-unread", "qfb-starred", "qfb-inaddrbook", "qfb-tags", "qfb-attachment"]
  : ["qfb-sticky", "qfd-dropdown"];
const buttons = ids.map(id => doc.getElementById(id));
const prompts = [
  win.document.querySelector('global-search-bar [slot="placeholder"]'),
  doc.querySelector('#qfb-qs-textbox [slot="placeholder"]'),
];
if (buttons.some(el => !el?.clientWidth) || prompts.some(el => !el?.textContent)) {
  return null;
}
return {
  missing: buttons.filter(el => style(el).backgroundImage == "none").map(el => el.id),
  pin: [bounds(buttons[0]).width, bounds(buttons[0]).height],
  hidden: prompts.filter(el => !bounds(el).width).map(el => el.textContent),
};
""", layout)
                self.assertEqual([], result["missing"])
                self.assertEqual([], result["hidden"])
                self.assertEqual(*result["pin"])

    def test_cards_keep_virtual_scroll_height_and_action_targets(self) -> None:
        for density in (0, 1, 2):
            for lines in (2, 3):
                with self.subTest(density=density, lines=lines):
                    self.execute(MAIL + """
Services.prefs.setIntPref("mail.uidensity", arguments[0]);
Services.prefs.setIntPref("mail.threadpane.cardsview.rowcount", arguments[1]);
""", density, lines)
                    result = self.wait_for(MAIL + """
const card = tree.querySelector('.card-layout[data-properties~="flagged"]');
const center = el => bounds(el).y + bounds(el).height / 2;
const unread = tree.querySelector('.card-layout[data-properties~="unread"]');
if (!card || !unread || tree.classList.contains("cards-row-compact") != (arguments[0] == 2)) {
  return null;
}
return {
  dot: center(unread.querySelector(".read-status")),
  sender: center(unread.querySelector(".sender")),
  height: bounds(card).height,
  expected: parseFloat(card.style.height),
  controls: [".tree-button-more", ".button-star"].map(selector => {
    const rect = bounds(card.querySelector(selector));
    return Math.min(rect.width, rect.height);
  }),
};
""", lines)
                    self.assertAlmostEqual(result["expected"], result["height"], delta=0.5)
                    self.assertGreaterEqual(min(result["controls"]), 16)
                    self.assertAlmostEqual(result["dot"], result["sender"], delta=2)

    def test_card_selection_paints_only_the_rounded_card(self) -> None:
        self.execute(MAIL + "tree.focus();")
        row, card = self.wait_for(MAIL + """
const row = tree.querySelector(".card-layout.selected.current");
if (!row || !tree.matches(":focus-within")) {
  return null;
}
const card = row.querySelector(".card-container");
card.getAnimations().forEach(animation => animation.finish());
return [style(row).backgroundColor, style(card).backgroundColor];
""")
        self.assertEqual("rgba(0, 0, 0, 0)", row)
        self.assertNotEqual(row, card)

    def test_message_actions_fit_narrow_reader(self) -> None:
        self.execute(MAIL + "win.resizeTo(1080, 800);")
        result = self.wait_for(MAIL + """
const bar = message?.getElementById("header-view-toolbar");
const reply = message?.querySelector("#hdrReplyAllButton .toolbarbutton-icon");
if (!bar?.clientWidth || !reply?.clientWidth || message.documentElement.clientWidth > 600) {
  return null;
}
const actions = Array.from(bar.children).filter(el => el.clientWidth);
return {
  clipped: actions.filter(el => bounds(el).right > message.documentElement.clientWidth ||
    bounds(el).left < 0).map(el => el.id),
  reply: [bounds(reply).width, bounds(reply).height],
};
""")
        self.assertEqual([], result["clipped"])
        self.assertEqual(16, min(result["reply"]))

    def test_saved_and_new_recipients_have_distinct_actions(self) -> None:
        icons = self.wait_for(MAIL + """
const buttons = [".in-address-book", ":not(.in-address-book)"].map(suffix =>
  message?.querySelector(".recipient-address-book-button" + suffix));
if (buttons.some(el => !el?.clientWidth)) {
  return null;
}
return buttons.map(el => style(el).maskImage);
""")
        self.assertNotEqual(*icons)

    def test_customized_folder_toolbar_keeps_hidden_buttons_hidden(self) -> None:
        widths = self.wait_for(MAIL + """
return ["folderPaneWriteMessage", "folderPaneGetMessages"].map(id => {
  const button = doc.getElementById(id);
  const hidden = button.hidden;
  button.hidden = true;
  const width = bounds(button).width;
  button.hidden = hidden;
  return width;
});
""")
        self.assertEqual([0, 0], widths)

    def test_selected_tab_has_visible_close_button_after_switching(self) -> None:
        self.execute(MAIL + 'win.document.getElementById("addressBookButton").click();')
        try:
            opacity, width, height = self.wait_for("""
const win = Services.wm.getMostRecentWindow("mail:3pane");
const button = win.document.querySelector(".tabmail-tab[selected] .tab-close-button");
if (!button?.clientWidth) {
  return null;
}
button.getAnimations().forEach(animation => animation.finish());
return [Number(win.getComputedStyle(button).opacity), button.clientWidth, button.clientHeight];
""")
            self.assertGreater(opacity, 0)
            self.assertEqual(width, height)
        finally:
            self.execute("""
const win = Services.wm.getMostRecentWindow("mail:3pane");
win.document.getElementById("tabmail").switchToTab(0);
""")

    def test_reduce_motion_prevents_press_scaling(self) -> None:
        self.execute(MAIL + 'Services.prefs.setIntPref("ui.prefersReducedMotion", 1);')
        try:
            transform, duration = self.wait_for(MAIL + """
// matchMedia can update a frame before the document has restyled.
if (!pane.matchMedia("(prefers-reduced-motion: reduce)").matches ||
    parseFloat(style(doc.documentElement).animationDuration) >= 0.001) {
  return null;
}
const button = doc.getElementById("folderPaneWriteMessage");
InspectorUtils.addPseudoClassLock(button, ":active");
try {
  button.getAnimations().forEach(animation => animation.finish());
  return [style(button).transform, style(button).transitionDuration];
} finally {
  InspectorUtils.removePseudoClassLock(button, ":active");
}
""")
            self.assertEqual("none", transform)
            self.assertEqual("0s", duration)
        finally:
            self.execute(MAIL + 'Services.prefs.clearUserPref("ui.prefersReducedMotion");')

    def test_address_book_respects_reduced_effects_and_tints_placeholder(self) -> None:
        self.execute(MAIL + """
Services.prefs.setIntPref("ui.prefersReducedMotion", 1);
Services.prefs.setIntPref("ui.prefersReducedTransparency", 1);
win.document.getElementById("addressBookButton").click();
""")
        try:
            result = self.wait_for("""
const win = Services.wm.getMostRecentWindow("mail:3pane");
const doc = win.document.getElementById("tabmail").currentTabInfo.browser?.contentDocument;
const cards = doc?.getElementById("cards");
if (!cards?.view?.rowCount) {
  return null;
}
cards.selectedIndex = 0;
const photo = doc.getElementById("viewContactPhoto");
if (!photo?.clientWidth || !photo.src.endsWith("/user.svg")) {
  return null;
}
const style = id => doc.defaultView.getComputedStyle(doc.getElementById(id));
return {
  stroke: style("viewContactPhoto").stroke,
  transition: style("booksPaneCreateContact").transitionDuration,
  blur: [style("booksPane").backdropFilter, style("cardsPaneHeader").backdropFilter],
};
""")
            self.assertNotEqual("none", result["stroke"])
            self.assertEqual("0s", result["transition"])
            self.assertEqual(["none", "none"], result["blur"])
        finally:
            self.execute("""
Services.prefs.clearUserPref("ui.prefersReducedMotion");
Services.prefs.clearUserPref("ui.prefersReducedTransparency");
const win = Services.wm.getMostRecentWindow("mail:3pane");
win.document.getElementById("tabmail").switchToTab(0);
""")

    def test_extension_tab_keeps_its_own_icon(self) -> None:
        mask = self.execute(MAIL + """
const icon = win.document.createElementNS("http://www.w3.org/1999/xhtml", "span");
icon.className = "tab-icon-image";
icon.setAttribute("src", "moz-extension://example/settings.svg");
win.document.documentElement.append(icon);
try {
  return style(icon).maskImage;
} finally {
  icon.remove();
}
""")
        self.assertEqual("none", mask)

    def test_sent_tab_does_not_paint_a_solid_square(self) -> None:
        self.execute(MAIL + """
doc.querySelector('#folderTree [data-folder-type="sent"] .container').click();
""")
        try:
            result = self.wait_for(MAIL + """
const icon = win.document.querySelector('.tab-icon-image[src$="/sent.svg"]');
return icon ? [style(icon).maskImage, style(icon).backgroundColor] : null;
""")
            self.assertTrue(result[0] != "none" or result[1] == "rgba(0, 0, 0, 0)")
        finally:
            self.execute(MAIL + """
doc.querySelector('#folderTree [data-folder-type="inbox"] .container').click();
""")
