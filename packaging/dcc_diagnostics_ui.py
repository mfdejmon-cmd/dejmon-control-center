# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""GTK4 diagnostic preview, local ZIP and user-controlled email draft."""
import json
import subprocess
import threading
from gi.repository import Gtk, GLib, Gio
import dcc_diagnostics as diag

def show(parent, language, state, events, *, smart_cache=None, event_timeline=(), record=lambda _: None):
    cs = language != "en"
    def t(czech, english):
        return czech if cs else english

    window = Gtk.Dialog(title=t("Zpětná vazba a diagnostika", "Feedback and diagnostics"),
                        transient_for=parent, modal=True, destroy_with_parent=True)
    window.set_default_size(710, 650)
    window.add_button(t("Zavřít", "Close"), Gtk.ResponseType.CLOSE)
    save = window.add_button(t("Uložit ZIP…", "Save ZIP…"), Gtk.ResponseType.ACCEPT)
    mail = window.add_button(t("Připravit e-mail…", "Prepare email…"), Gtk.ResponseType.APPLY)
    save.set_sensitive(False)
    mail.set_sensitive(False)
    content = window.get_content_area()
    content.set_spacing(8)
    for side in ("top", "bottom", "start", "end"):
        getattr(content, "set_margin_" + side)(12)

    def label(czech, english):
        widget = Gtk.Label(label=t(czech, english), xalign=0, wrap=True)
        content.append(widget)
        return widget

    label("Záznam obsahuje náhodné ID instalace a záznamu. Nečte hesla, sériová čísla, IP/MAC adresy ani systémové logy. Nic se neodesílá automaticky. Před sdílením zkontrolujte náhled.",
          "The report includes random installation and report IDs. It does not read passwords, serial numbers, IP/MAC addresses or system logs. Nothing is sent automatically. Review the preview before sharing.")
    label("SMART: pouze dříve ručně načtené údaje v této relaci, bez nového dotazu.",
          "SMART: only previously requested readings in this session; no new query.")
    hostname = diag.local_hostname()
    host_check = Gtk.CheckButton(label=t("Přidat název počítače (může obsahovat osobní údaje)",
                                          "Include hostname (may contain personal information)"))
    host_check.set_sensitive(hostname is not None)
    if hostname:
        host_check.set_tooltip_text(hostname)
    content.append(host_check)
    label("Popis problému (nepovinný, max. 4 000 znaků; bez osobních údajů):",
          "Problem description (optional, max. 4,000 characters; no personal information):")
    note = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
    note.add_css_class("dcc-diagnostic-note")
    note_scroll = Gtk.ScrolledWindow(min_content_height=65)
    note_scroll.set_child(note)
    content.append(note_scroll)
    label("Náhled všech údajů, které budou v ZIP:", "Preview of all data that will be in the ZIP:")
    # Selectable plain text, not the TextView that rendered blank on Zorin.
    output = Gtk.Label(label="", xalign=0, yalign=0, wrap=True,
                       selectable=True, max_width_chars=90)
    output.add_css_class("dcc-diagnostic-preview")
    output.set_margin_start(8)
    output.set_margin_end(8)
    output.set_margin_top(8)
    output.set_margin_bottom(8)
    css = Gtk.CssProvider()
    css.load_from_data(b"""
        label.dcc-diagnostic-preview {
            color: #17212b; background-color: #ffffff; font-family: monospace;
        }
        label.dcc-diagnostic-preview selection {
            color: #ffffff; background-color: #245080;
        }
        textview.dcc-diagnostic-note, textview.dcc-diagnostic-note text {
            color: #17212b; background-color: #ffffff;
        }
        textview.dcc-diagnostic-note text selection {
            color: #ffffff; background-color: #245080;
        }
    """)
    display = window.get_display()
    Gtk.StyleContext.add_provider_for_display(display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=160)
    scroll.set_child(output)
    content.append(scroll)
    subject_label = label("", "")
    subject_label.set_selectable(True)
    status = label("Načítám diagnostiku…", "Collecting diagnostics…")
    status.set_selectable(True)
    label("E-mail: " + diag.EMAIL_ADDRESS + " — ZIP uložte, zkontrolujte přílohu v poště a sami potvrďte odeslání.",
          "Email: " + diag.EMAIL_ADDRESS + " — save the ZIP, check the attachment in your mail app and send it yourself.")
    result = None
    shown = None
    alive = True
    selecting = False
    mail_pending = False
    last_saved = None

    def sensitivity():
        save.set_sensitive(shown is not None and not selecting)
        mail.set_sensitive(shown is not None and not selecting and not mail_pending)
        note.set_sensitive(not selecting)
        host_check.set_sensitive(hostname is not None and not selecting)

    def refresh(*_):
        nonlocal shown
        if result is None or not alive:
            return
        buffer = note.get_buffer()
        value = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        if len(value) > diag.NOTE_LIMIT:
            shown = None
            output.set_text(t("Popis je příliš dlouhý.", "Description is too long."))
            subject_label.set_text("")
            status.set_text(t("Zkraťte popis na 4 000 znaků.", "Shorten description to 4,000 characters."))
        else:
            report = {**result, "identity": {**result["identity"],
                       "hostname": hostname if host_check.get_active() else None}}
            shown = diag.preview(report, value)
            output.set_text(shown)
            _, subject = diag.report_labels(report)
            subject_label.set_text(t("Předmět: ", "Subject: ") + subject)
            if report["identity"]["installation_id"] is None:
                status.set_text(t("ID instalace nelze uložit; záznam má vlastní ID. Zkontrolujte údaje.",
                                  "Installation ID could not be stored; the report has its own ID. Review the data."))
            else:
                status.set_text(t("Zkontrolujte údaje před sdílením.", "Review the data before sharing."))
        sensitivity()

    def done(data):
        nonlocal result
        if alive:
            if data is None:
                status.set_text(t("Diagnostiku se nepodařilo načíst.", "Could not collect diagnostics."))
            else:
                result = data
                refresh()
        return False

    def worker():
        try:
            data = diag.snapshot(ui=state, events=events, smart_cache=smart_cache, event_timeline=event_timeline)
        except Exception:
            data = None
        GLib.idle_add(done, data)

    def closed(*_):
        nonlocal alive
        if alive:
            Gtk.StyleContext.remove_provider_for_display(display, css)
        alive = False
        return False

    def open_email(path, report):
        nonlocal mail_pending
        mail_pending = True
        sensitivity()
        _, subject = diag.report_labels(report)
        def finished(outcome):
            nonlocal mail_pending
            mail_pending = False
            record(outcome)
            if alive:
                prefix = (t("Poštovní klient byl spuštěn. Zkontrolujte přílohu a stiskněte Odeslat. Doručení DCC neověřuje.",
                            "Mail client invoked. Check the attachment and click Send. DCC cannot verify delivery.")
                          if outcome != "mail_draft_launch_failed" else
                          t("Poštu se nepodařilo otevřít. Vytvořte e-mail ručně a přiložte ZIP.",
                            "Could not open mail. Compose manually and attach the ZIP."))
                status.set_text(prefix + "\n" + diag.EMAIL_ADDRESS + "\n" + subject +
                                "\n" + t("Příloha: ", "Attachment: ") + path)
                sensitivity()
            return False

        status.set_text(t("Otevírám poštu. Nic nebylo automaticky odesláno. Pokud příloha chybí, přiložte tento ZIP ručně.",
                          "Opening mail. Nothing was sent automatically. If the attachment is missing, attach this ZIP manually.")
                        + "\n" + diag.EMAIL_ADDRESS + "\n" + subject + "\n" + path)
        record("mail_draft_requested")
        def launch():
            try:
                app = Gio.AppInfo.get_default_for_uri_scheme("mailto")
                command = diag.mail_launch_command(report, path, language,
                    app.get_id() if app else "", app.get_executable() if app else "")
                proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    code = proc.wait(timeout=4)
                    outcome = "mail_draft_launch_ok" if code == 0 else "mail_draft_launch_failed"
                except subprocess.TimeoutExpired:
                    # A running compose process may stay alive; never kill it.
                    GLib.idle_add(finished, "mail_draft_process_running")
                    proc.wait()
                    return
            except (OSError, ValueError, subprocess.SubprocessError, GLib.Error):
                outcome = "mail_draft_launch_failed"
            GLib.idle_add(finished, outcome)
        threading.Thread(target=launch, daemon=True).start()

    def respond(dialog, response):
        nonlocal selecting
        if response not in (Gtk.ResponseType.ACCEPT, Gtk.ResponseType.APPLY):
            closed()
            dialog.destroy()
            return
        sending = response == Gtk.ResponseType.APPLY
        if shown is None or selecting or (sending and mail_pending):
            return
        # Freeze the exact reviewed data while the save dialog is open.
        content_to_save = shown
        report_to_save = json.loads(content_to_save)
        if sending and last_saved is not None and diag.zip_matches(last_saved, content_to_save):
            open_email(last_saved, report_to_save)
            return
        selecting = True
        sensitivity()
        chooser = Gtk.FileChooserDialog(
                    title=t("Uložit přílohu a otevřít e-mail", "Save attachment and open email") if sending else
                          t("Uložit diagnostiku", "Save diagnostic report"),
                    transient_for=window, action=Gtk.FileChooserAction.SAVE,
                    modal=True, destroy_with_parent=True)
        chooser.add_button(t("Zrušit", "Cancel"), Gtk.ResponseType.CANCEL)
        chooser.add_button(t("Uložit a otevřít poštu", "Save and open mail") if sending else
                           t("Uložit", "Save"), Gtk.ResponseType.ACCEPT)
        chooser.set_current_name(diag.report_labels(report_to_save)[0])

        def chosen(picker, response):
            nonlocal selecting, last_saved
            target = picker.get_file() if response == Gtk.ResponseType.ACCEPT else None
            picker.destroy()
            selecting = False
            if not alive:
                return
            sensitivity()
            if target is None:
                return
            path = target.get_path()
            if path is None:
                status.set_text(t("Vyberte místní soubor.", "Choose a local file."))
                return
            try:
                diag.save_zip(path, content_to_save)
            except FileExistsError:
                if not sending or not diag.zip_matches(path, content_to_save):
                    if sending:
                        record("mail_zip_save_failed")
                    status.set_text(t("Soubor již existuje. Vyberte jiný název.", "File already exists. Choose a different name."))
                    return
            except (OSError, ValueError):
                if sending:
                    record("mail_zip_save_failed")
                status.set_text(t("Složku nelze použít nebo chybí přípona .zip.", "Cannot save here, or .zip suffix is missing."))
                return
            last_saved = path
            if sending:
                open_email(path, report_to_save)
            else:
                status.set_text(t("ZIP uložen. Nic nebylo odesláno.", "ZIP saved. Nothing was sent.") + "\n" + path)
        chooser.connect("response", chosen)
        chooser.present()

    note.get_buffer().connect("changed", refresh)
    host_check.connect("toggled", refresh)
    window.connect("response", respond)
    window.connect("close-request", closed)
    window.present()
    threading.Thread(target=worker, daemon=True).start()
    return window
