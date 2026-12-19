# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Miroslav Fotyi (Dejmon)
"""Integration check. Run only on an isolated bus:
dbus-run-session -- /usr/bin/python3 -B tests/check_tray_dbus.py
"""
import ast
import base64
import os
from pathlib import Path
import sys
import time
import zlib
from gi.repository import Gio, GLib

source=Path(__file__).resolve().parents[1]/"main_upraveny_v57_panel.py"
sys.path.insert(0,str(source.parent))
from build import preview_source
nodes=ast.parse(preview_source()).body
selected=[n for n in nodes if
    isinstance(n,ast.ClassDef) and n.name in ("DccTray", "TrayVisibility") or
    isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="DCC_TRAY_PIXMAPS" for t in n.targets)]
ns={"Gio":Gio,"GLib":GLib,"base64":base64,"zlib":zlib,"sys":sys,"os":os}
exec(compile(ast.Module(body=selected,type_ignores=[]),str(source),"exec"),ns)
Tray=ns["DccTray"]
ctx=GLib.MainContext.default()

def until(predicate, seconds=5):
    deadline=time.monotonic()+seconds
    while not predicate() and time.monotonic()<deadline:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(.005)
    assert predicate(), "Timed out waiting for D-Bus"

def new_conn():
    return Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT|Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,None,None)

def call(conn, target, path, interface, method, params):
    answers=[]
    def finish(c,result,_):
        try:
            answers.append(c.call_finish(result).unpack())
        except GLib.Error as exc:
            answers.append(exc)
    conn.call(target,path,interface,method,params,None,Gio.DBusCallFlags.NONE,2000,None,finish,None)
    until(lambda: answers)
    return answers[0]

watcher=new_conn()
client=new_conn()
watcher_info=Gio.DBusNodeInfo.new_for_xml("""<node>
<interface name="org.kde.StatusNotifierWatcher">
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/>
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
</interface></node>""")
host=False
format_type=os.environ.get("DCC_TEST_WATCHER_FORMAT","gnome")
background=["/org/ayatana/NotificationItem/software_update_available",
            "/org/ayatana/NotificationItem/dropbox_client_3325",
            "/org/ayatana/appindicator/Betterbird_systray_icon",
            ":1.232","org.kde.StatusNotifierItem-5129-7",
            "/StatusNotifierItem"] if format_type=="zorin" else []
items=background.copy()
def registration_id(unique,path):
    if format_type=="zorin":
        return tray.service_name
    if format_type=="gnome":
        return unique+"@"+path
    if format_type=="bare":
        return unique
    return unique+path
def get_property(_c,_s,_p,_i,name):
    return GLib.Variant("b",host) if name=="IsStatusNotifierHostRegistered" else GLib.Variant("as",items)

def method(_c,sender,_p,_i,name,params,inv):
    assert name=="RegisterStatusNotifierItem"
    service=params.unpack()[0]
    assert service==tray.service_name and service.startswith("org.kde.StatusNotifierItem-")
    owner=watcher.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus",
        "GetNameOwner",GLib.Variant("(s)",(service,)),None,Gio.DBusCallFlags.NONE,2000,None)
    assert owner.unpack()==(sender,)
    item=registration_id(sender,Tray.ITEM_PATH)
    if item not in items:
        items.append(item)
    inv.return_value(GLib.Variant("()",()))

watcher.register_object(Tray.WATCHER_PATH,watcher_info.interfaces[0],method,get_property,None)
def name_action(action):
    v=GLib.Variant("(su)",(Tray.WATCHER,0)) if action=="RequestName" else GLib.Variant("(s)",(Tray.WATCHER,))
    result=watcher.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus",
        action,v,None,Gio.DBusCallFlags.NONE,2000,None)
    assert result.unpack()==(1,)

events=[]
visible=True
def show_window():
    global visible
    visible=True
    events.append("show")
def hide_windows():
    global visible
    visible=False
    events.append("hide")
    return True
def update_button(ready):
    events.append(ready)
def minimized_window():
    global visible
    visible=True
    events.append("minimized")
    return True
visibility=ns["TrayVisibility"](show_window,hide_windows,update_button,restore_minimized=minimized_window)
visibility.LOSS_GRACE_MS=150
tray=Tray(lambda s: {"Zobrazit panel":"Show panel","Skrýt panel":"Hide panel","Ukončit program":"Quit application"}.get(s,s),
          visibility.show,visibility.hide,lambda:events.append("quit"),visibility.changed)
tray.start()
until(lambda:bool(tray.ids))
until(lambda:not tray.pending)
assert not tray.ready
print("PASS: missing watcher does not enable hiding")

name_action("RequestName")
until(lambda:not tray.pending)
tray.poll()
until(lambda:not tray.pending)
assert not tray.ready and items==background
print("PASS: watcher without host does not enable hiding")

host=True
tray.poll()
until(lambda:len(items)>len(background) and not tray.pending)
assert not tray.ready
tray.poll()
until(lambda:tray.ready)
target=tray.connection.get_unique_name()
assert items==background+[registration_id(target,Tray.ITEM_PATH)]
print("PASS: confirmed host and item registration: "+format_type)
# The toolbar button and tray menu both call TrayVisibility.hide.
visibility.hide()
assert not visible and visibility.hidden
visibility.show()
assert visible and not visibility.hidden
del events[1:]
print("PASS: confirmed host allows toolbar hide and show")

def get_all(interface,path):
    return call(client,tray.service_name,path,"org.freedesktop.DBus.Properties","GetAll",GLib.Variant("(s)",(interface,)))[0]

props=get_all(Tray.ITEM,Tray.ITEM_PATH)
assert props["Id"]=="dejmon-control-center"
assert props["Menu"]==Tray.MENU_PATH and not props["ItemIsMenu"]
assert props["WindowId"]==0 and props["Status"]=="Active"
assert [p[0] for p in props["IconPixmap"]]==[16,22,32,48,64]
assert all(len(p[2])==4*p[0]*p[1] for p in props["IconPixmap"])
assert get_all(Tray.MENU,Tray.MENU_PATH)["Version"]==4
print("PASS: item properties and approved icon pixmaps")

def menu(name, params):
    return call(client,target,Tray.MENU_PATH,Tray.MENU,name,params)
layout=menu("GetLayout",GLib.Variant("(iias)",(0,-1,[])))
assert layout[0]==1
children=layout[1][2]
assert [n[1]["label"] for n in children]==["Show panel","Hide panel","Quit application"]
assert menu("GetGroupProperties",GLib.Variant("(aias)",([2],["label"])))==([(2,{"label":"Hide panel"})],)
assert menu("GetProperty",GLib.Variant("(is)",(1,"label")))==("Show panel",)
assert menu("AboutToShow",GLib.Variant("(i)",(0,)))==(False,)
assert menu("AboutToShowGroup",GLib.Variant("(ai)",([0,5],)))==([],[5])
assert isinstance(menu("GetLayout",GLib.Variant("(iias)",(99,0,[]))),GLib.Error)
print("PASS: D-Bus menu layout, translation, properties and invalid item handling")

for method in ("Activate","SecondaryActivate"):
    assert call(client,target,Tray.ITEM_PATH,Tray.ITEM,method,GLib.Variant("(ii)",(0,0)))==()
for item in (1,2,3):
    assert menu("Event",GLib.Variant("(isvu)",(item,"clicked",GLib.Variant("i",0),0)))==()
    if item==2:
        until(lambda:not visible and visibility.hidden)
assert menu("EventGroup",GLib.Variant("(a(isvu))", ([(99,"clicked",GLib.Variant("i",0),0)],)))==([99],)
until(lambda:events.count("quit")==1)
assert events[1:]==["show","show","show","hide","quit"],events
print("PASS: activation, secondary activation and all three menu callbacks")

host=False
tray.poll()
until(lambda:not tray.ready)
until(lambda:visible and not visibility.hidden)
assert events[-2:] == [False,"minimized"]
host=True
tray.poll()
until(lambda:tray.ready)
name_action("ReleaseName")
until(lambda:not tray.ready)
assert events[-1] is False
items[:]=background
name_action("RequestName")
until(lambda:tray.ready)
assert items==background+[registration_id(target,Tray.ITEM_PATH)]
print("PASS: fallback after host loss, watcher restart and re-registration")

tray.stop()
until(lambda:not tray.ready)
assert not tray.ids and not tray.timer
assert isinstance(call(client,target,Tray.ITEM_PATH,Tray.ITEM,"Activate",GLib.Variant("(ii)",(0,0))),GLib.Error)
print("PASS: cleanup stops polling and removes D-Bus objects")

assert call(client,"org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus",
            "NameHasOwner",GLib.Variant("(s)",(tray.service_name,)))==(False,)
print("PASS: named service released")
