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

    def test_only_unread_cards_paint_a_dot_even_when_selected(self) -> None:
        # Thunderbird 154 leaves the read indicator in the layout. Newer builds
        # hide it, so also check the computed fill of the hidden element.
        self.execute('Services.prefs.setBoolPref("mailnews.mark_message_read.auto", false);')
        self.addCleanup(self.execute, 'Services.prefs.clearUserPref("mailnews.mark_message_read.auto");')
        for state in ("read", "unread"):
            with self.subTest(state=state):
                result = self.wait_for(MAIL + """
const row = tree.querySelector('.card-layout:not(.selected)[data-properties~="' + arguments[0] + '"]');
const dot = row?.querySelector(".read-status");
if (!dot) {
  return null;
}
const resting = style(dot).backgroundColor;
tree.selectedIndex = row.index;
tree.focus();
if (!row.classList.contains("selected") || !tree.matches(":focus-within")) {
  return null;
}
const card = row.querySelector(".card-container");
card.getAnimations().forEach(animation => animation.finish());
return [resting, style(dot).backgroundColor, style(card).backgroundColor, bounds(dot).width];
""", state)
                resting, ink, background, width = result
                if state == "read":
                    self.assertEqual("rgba(0, 0, 0, 0)", resting)
                    self.assertEqual("rgba(0, 0, 0, 0)", ink)
                else:
                    self.assertGreater(width, 0)
                    self.assertNotEqual("rgba(0, 0, 0, 0)", resting)
                    self.assertNotEqual("rgba(0, 0, 0, 0)", ink)
                    self.assertNotEqual(background, ink)

    def test_light_mode_resting_controls_and_cards_are_visible(self) -> None:
        self.execute(MAIL + """
Services.prefs.setIntPref("ui.systemUsesDarkTheme", 0);
win.document.getElementById("addressBookButton").click();
tabs.switchToTab(0);
""")
        try:
            result = self.wait_for(MAIL + """
const restingTab = win.document.querySelector(".tabmail-tab:not([selected]) .tab-background");
const card = tree.querySelector(".card-layout:not(.selected, :hover) .card-container");
if (!restingTab?.clientWidth || !card || !pane.matchMedia("(prefers-color-scheme: light)").matches) {
  return null;
}
const buttons = ["threadPaneQuickFilterButton", "threadPaneDisplayButton"].map(id => doc.getElementById(id));
return [style(card).borderTopColor, ...[restingTab, ...buttons].map(el => style(el).backgroundColor)];
""")
            self.assertNotIn("rgba(0, 0, 0, 0)", result)
        finally:
            self.execute('Services.prefs.clearUserPref("ui.systemUsesDarkTheme");')

    def test_tasks_keep_rows_and_column_headings_inset_together(self) -> None:
        self.execute(MAIL + 'win.document.getElementById("tasksButton").click();')
        try:
            left, right, offset, overflow = self.wait_for("""
const doc = Services.wm.getMostRecentWindow("mail:3pane").document;
const tree = doc.getElementById("calendar-task-tree");
if (!tree?.clientWidth || tree.view?.rowCount != 3) {
  return null;
}
const outer = tree.getBoundingClientRect();
const rows = tree.querySelector("treechildren").getBoundingClientRect();
const header = tree.querySelector("treecols");
return [rows.left - outer.left, outer.right - rows.right,
  rows.left - header.getBoundingClientRect().left, header.scrollWidth - header.clientWidth];
""")
            self.assertGreaterEqual(min(left, right), 4)
            self.assertAlmostEqual(offset, 0, delta=1)
            self.assertLessEqual(overflow, 1)
        finally:
            self.execute("""
Services.wm.getMostRecentWindow("mail:3pane").document.getElementById("tabmail").switchToTab(0);
""")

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

    def test_active_tab_keeps_its_fill_and_close_button_after_switching(self) -> None:
        self.execute(MAIL + 'win.document.getElementById("addressBookButton").click();')
        try:
            opacity, width, height, fill, hover, resting = self.wait_for("""
const win = Services.wm.getMostRecentWindow("mail:3pane");
const tab = win.document.querySelector(".tabmail-tab[selected]");
const button = tab?.querySelector(".tab-close-button");
const other = win.document.querySelector(".tabmail-tab:not([selected]) .tab-background");
if (!button?.clientWidth || !other) {
  return null;
}
const background = tab.querySelector(".tab-background");
const fill = el => win.getComputedStyle(el).backgroundColor;
button.getAnimations().forEach(animation => animation.finish());
const before = fill(background);
InspectorUtils.addPseudoClassLock(tab, ":hover");
try {
  background.getAnimations().forEach(animation => animation.finish());
  return [Number(win.getComputedStyle(button).opacity), button.clientWidth, button.clientHeight,
          before, fill(background), fill(other)];
} finally {
  InspectorUtils.removePseudoClassLock(tab, ":hover");
}
""")
            self.assertGreater(opacity, 0)
            self.assertEqual(width, height)
            self.assertNotEqual(resting, fill)
            self.assertEqual(fill, hover)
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
    !style(doc.documentElement).getPropertyValue("--lb-reduced-transform")) {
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

    def test_wide_table_distinguishes_sort_and_keeps_hover_weight_stable(self) -> None:
        self.execute(MAIL + """
Services.prefs.setIntPref("mail.pane_config.dynamic", 0);
Services.prefs.setIntPref("mail.threadpane.listview", 1);
""")
        sorted_weight, normal, hover, odd, even = self.wait_for(MAIL + """
const sorted = tree.querySelector("th[aria-sort] button:first-child");
const other = tree.querySelector("th:not([aria-sort]) #subjectColButton");
const rows = Array.from(tree.querySelectorAll(".table-layout:not(.selected, :hover)"));
const odd = rows.find(row => row.index % 2 == 1);
const even = rows.find(row => row.index % 2 == 0);
if (!sorted?.clientWidth || !other?.clientWidth || !odd || !even || tree.clientWidth < 760) {
  return null;
}
for (const row of [odd, even]) {
  row.getAnimations().forEach(animation => animation.finish());
}
const normal = Number(style(other).fontWeight);
InspectorUtils.addPseudoClassLock(other, ":hover");
try {
  return [Number(style(sorted).fontWeight), normal, Number(style(other).fontWeight),
    style(odd).backgroundColor, style(even).backgroundColor];
} finally {
  InspectorUtils.removePseudoClassLock(other, ":hover");
}
""")
        self.assertGreater(sorted_weight, normal)
        self.assertEqual(normal, hover)
        self.assertNotEqual(odd, even)

    def test_selected_table_icons_use_selection_foreground(self) -> None:
        self.execute(MAIL + """
Services.prefs.setIntPref("mail.pane_config.dynamic", 0);
Services.prefs.setIntPref("mail.threadpane.listview", 1);
tree.focus();
""")
        try:
            ink, background, dot, attachment = self.wait_for(MAIL + """
const row = tree.querySelector('.table-layout[data-properties~="unread"]:not([data-properties~="attach"])');
const clip = tree.querySelector('.table-layout.selected[data-properties~="attach"] .attachmentcol-column img');
if (!row || !clip || !tree.matches(":focus-within")) {
  return null;
}
if (!row.classList.contains("selected")) {
  tree.toggleSelectionAtIndex(row.index);
  return null;
}
const dot = row.querySelector(".tree-button-unread img");
for (const el of [row, dot, clip]) {
  el.getAnimations().forEach(animation => animation.finish());
}
return [style(row).color, style(row).backgroundColor, style(dot).fill, style(clip).stroke];
""")
            self.assertNotEqual(background, dot)
            self.assertEqual(ink, dot)
            self.assertEqual(ink, attachment)
        finally:
            self.execute(MAIL + "tree.selectedIndex = 0;")

    def test_larger_ui_text_fits_cards_and_today_pane(self) -> None:
        self.execute(MAIL + "win.UIFontSize.size = 17;")
        try:
            result = self.wait_for(MAIL + """
const card = tree.querySelector(".card-layout.selected");
const roots = [win.document, doc, message].map(view => view?.documentElement);
if (!card || roots.some(root => root?.style.fontSize != "17px")) {
  return null;
}
return {
  sizes: roots.map(root => style(root).fontSize),
  sender: style(card.querySelector(".sender")).fontSize,
  subject: parseFloat(style(card.querySelector(".subject")).fontSize),
  height: bounds(card).height,
  expected: parseFloat(card.style.height),
  pickerEdge: bounds(win.document.getElementById("miniday-dropdown-button")).right,
  paneEdge: bounds(win.document.getElementById("today-pane-panel")).right,
};
""")
            self.assertLessEqual(result["pickerEdge"], result["paneEdge"])
            self.assertEqual(["17px"] * 3, result["sizes"])
            self.assertEqual("17px", result["sender"])
            self.assertGreater(result["subject"], 13)
            self.assertAlmostEqual(result["expected"], result["height"], delta=0.5)
        finally:
            self.execute(MAIL + 'Services.prefs.clearUserPref("mail.uifontsize");')

    def test_folder_heading_and_selection_count_fit_together(self) -> None:
        self.execute(MAIL + "win.UIFontSize.size = 17; tree.toggleSelectionAtIndex(1);")
        try:
            name_size, count_size, overflow, clipped = self.wait_for(MAIL + """
const title = doc.getElementById("threadPaneFolderName");
const count = doc.getElementById("threadPaneSelectedCount");
if (doc.documentElement.style.fontSize != "17px" || !bounds(count).width || !count.textContent) {
  return null;
}
const end = doc.querySelector("#threadPaneHeaderBar .list-header-bar-container-end");
return [parseFloat(style(title).fontSize), parseFloat(style(count).fontSize),
  bounds(count).right - bounds(end).left,
  [title, count].filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.id)];
""")
            self.assertGreater(name_size, count_size)
            self.assertLessEqual(overflow, 0)
            self.assertEqual([], clipped)
        finally:
            self.execute(MAIL + """
Services.prefs.clearUserPref("mail.uifontsize");
tree.selectedIndex = 0;
""")

    def test_selection_summary_wraps_long_text_and_keeps_actions_in_view(self) -> None:
        self.execute(MAIL + "win.resizeTo(1080, 800); tree.toggleSelectionAtIndex(1);")
        try:
            result = self.wait_for(MAIL + """
const summary = doc.getElementById("multiMessageBrowser").contentDocument;
const subject = summary?.querySelector("#messageList button.subject");
if (!subject?.clientWidth || summary.documentElement.clientWidth > 500) {
  return null;
}
const content = summary.getElementById("content");
const actions = summary.querySelectorAll("#header-view-toolbar > *");
const original = subject.textContent;
const item = subject.closest("li");
const classes = item.className;
try {
  subject.textContent = "LongReference".repeat(12);
  item.classList.add("starred", "unread");
  const dot = summary.defaultView.getComputedStyle(item, "::before");
  const star = summary.getElementById("starMessageButton");
  const center = el => bounds(el).y + bounds(el).height / 2;
  return {
    markerGap: bounds(item).top + parseFloat(dot.top) - bounds(item.querySelector(".star")).bottom,
    starOffset: center(star.querySelector("img")) - center(star),
    overflow: content.scrollWidth - content.clientWidth,
    clipped: Array.from(actions).filter(el => bounds(el).left < 0 ||
      bounds(el).right > summary.documentElement.clientWidth).map(el => el.id),
    star: bounds(star).width,
  };
} finally {
  subject.textContent = original;
  item.className = classes;
}
""")
            self.assertGreaterEqual(result["markerGap"], 0)
            self.assertLessEqual(result["overflow"], 1)
            self.assertEqual([], result["clipped"])
            self.assertGreaterEqual(result["star"], 26)
            self.assertAlmostEqual(result["starOffset"], 0, delta=0.5)
        finally:
            self.execute(MAIL + "tree.selectedIndex = 0;")

    def test_long_reader_subject_wraps_with_a_height_limit(self) -> None:
        height, line, overflow = self.wait_for(MAIL + """
const subject = message?.getElementById("expandedsubjectBox");
if (!subject?.clientWidth || !subject.textContent.trim()) {
  return null;
}
const value = subject.querySelector(".header-row-value");
const old = value.textContent;
try {
  value.textContent = "Planning the spring launch 📬 ".repeat(18);
  return [bounds(subject).height, parseFloat(style(subject).lineHeight),
    subject.scrollWidth - subject.clientWidth];
} finally {
  value.textContent = old;
}
""")
        self.assertGreater(height, line * 1.5)
        self.assertLessEqual(height, line * 3 + 2)
        self.assertLessEqual(overflow, 1)


class ComposeIntegrationTest(ThunderbirdTestCase):
    surface = "compose"

    def test_compose_controls_clear_the_native_titlebar(self) -> None:
        top, bottom = self.wait_for("""
const doc = Services.wm.getMostRecentWindow("msgcompose")?.document;
const send = doc?.getElementById("button-send");
if (doc?.readyState != "complete" || !send?.clientWidth || !doc.getElementById("titlebar").clientHeight) {
  return null;
}
const button = send.getBoundingClientRect();
const title = doc.getElementById("titlebar").getBoundingClientRect();
const toolbar = doc.getElementById("composeToolbar2").getBoundingClientRect();
return [button.top - title.bottom, toolbar.bottom - button.bottom];
""")
        self.assertGreaterEqual(top, 4)
        self.assertAlmostEqual(top, bottom, delta=1)
