import base64
import glob
import io
import math
import os
import urllib.parse
import folium
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# 1. Základné nastavenie aplikácie
st.set_page_config(
    page_title="AEROFLUX | Global Delivery - Slovakia Network",
    layout="wide",
)

# Spracovanie URL parametrov (?start=1 pre vstup z mapy, ?intro=1 pre návrat na úvod)
if st.query_params.get("start") == "1":
    st.session_state["page"] = "main"
    st.query_params.clear()
    st.rerun()

if st.query_params.get("intro") == "1":
    st.session_state["page"] = "intro"
    st.query_params.clear()
    st.rerun()

# --- INICIALIZÁCIA SESSION STATE ---
if "page" not in st.session_state:
    st.session_state.page = "intro"

if "lang" not in st.session_state:
    st.session_state.lang = "sk"

if "user_account" not in st.session_state:
    st.session_state.user_account = None

if "city_select" not in st.session_state:
    st.session_state.city_select = "Košice"

if "day_select" not in st.session_state:
    st.session_state.day_select = "Pondelok"

PACKAGE_COLUMNS = [
    "ID_balíka",
    "Adresa",
    "Lat",
    "Lon",
    "Priorita_do_času",
    "Zóna",
    "Doručené",
    "Zmazať",
]

if "cities_data" not in st.session_state:
    st.session_state.cities_data = {
        "Košice": {
            "Pondelok": [
                {"ID_balíka": "AF-KE-101", "Adresa": "Hlavná 58", "Lat": 48.7226, "Lon": 21.2575, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-KE-102", "Adresa": "Alžbetina 12", "Lat": 48.7196, "Lon": 21.2559, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-KE-103", "Adresa": "Národná trieda", "Lat": 48.7360, "Lon": 21.2580, "Priorita_do_času": "10:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-KE-104", "Adresa": "Tomášikova 15", "Lat": 48.7350, "Lon": 21.2500, "Priorita_do_času": "", "Zóna": "Auto"},
            ],
            "Utorok": [
                {"ID_balíka": "AF-KE-201", "Adresa": "Trieda SNP 1", "Lat": 48.7231, "Lon": 21.2384, "Priorita_do_času": "09:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-KE-202", "Adresa": "Toryská 5", "Lat": 48.7161, "Lon": 21.2372, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-KE-203", "Adresa": "Wuppertálska 10", "Lat": 48.7100, "Lon": 21.2150, "Priorita_do_času": "14:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-KE-204", "Adresa": "Moskovská trieda", "Lat": 48.7150, "Lon": 21.2130, "Priorita_do_času": "", "Zóna": "Auto"},
            ],
            "Streda": [],
            "Štvrtok": [],
            "Piatok": [],
        },
        "Bratislava": {
            "Pondelok": [
                {"ID_balíka": "AF-BA-101", "Adresa": "Obchodná ulica", "Lat": 48.1472, "Lon": 17.1114, "Priorita_do_času": "10:00", "Zóna": "Pešia"},
                {"ID_balíka": "AF-BA-102", "Adresa": "Michalská", "Lat": 48.1444, "Lon": 17.1067, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-BA-103", "Adresa": "Ružinovská", "Lat": 48.1565, "Lon": 17.1524, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-BA-104", "Adresa": "Záhradnícka", "Lat": 48.1530, "Lon": 17.1350, "Priorita_do_času": "13:00", "Zóna": "Auto"},
            ],
            "Utorok": [
                {"ID_balíka": "AF-BA-201", "Adresa": "Panónska cesta", "Lat": 48.1150, "Lon": 17.0980, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-BA-202", "Adresa": "Einsteinova", "Lat": 48.1310, "Lon": 17.1000, "Priorita_do_času": "11:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-BA-203", "Adresa": "Kopčianska", "Lat": 48.1110, "Lon": 17.0900, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-BA-204", "Adresa": "Viedenská cesta", "Lat": 48.1360, "Lon": 17.0960, "Priorita_do_času": "", "Zóna": "Auto"},
            ],
            "Streda": [],
            "Štvrtok": [],
            "Piatok": [],
        },
        "Nitra": {
            "Pondelok": [
                {"ID_balíka": "AF-NR-101", "Adresa": "Štefánikova trieda", "Lat": 48.3090, "Lon": 18.0870, "Priorita_do_času": "09:00", "Zóna": "Pešia"},
                {"ID_balíka": "AF-NR-102", "Adresa": "Radlinského", "Lat": 48.3110, "Lon": 18.0850, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-NR-103", "Adresa": "Farská", "Lat": 48.3125, "Lon": 18.0875, "Priorita_do_času": "11:30", "Zóna": "Pešia"},
                {"ID_balíka": "AF-NR-104", "Adresa": "Palárikova", "Lat": 48.3080, "Lon": 18.0860, "Priorita_do_času": "", "Zóna": "Auto"},
            ],
            "Utorok": [
                {"ID_balíka": "AF-NR-201", "Adresa": "Tr. Andreja Hlinku", "Lat": 48.3080, "Lon": 18.1000, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-NR-202", "Adresa": "Výstavná", "Lat": 48.3050, "Lon": 18.0950, "Priorita_do_času": "13:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-NR-203", "Adresa": "Dlhá", "Lat": 48.3000, "Lon": 18.1100, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-NR-204", "Adresa": "Akademická", "Lat": 48.3020, "Lon": 18.0980, "Priorita_do_času": "", "Zóna": "Auto"},
            ],
            "Streda": [],
            "Štvrtok": [],
            "Piatok": [],
        },
        "Prešov": {
            "Pondelok": [
                {"ID_balíka": "AF-PO-101", "Adresa": "Hlavná ulica", "Lat": 48.9970, "Lon": 21.2400, "Priorita_do_času": "10:00", "Zóna": "Pešia"},
                {"ID_balíka": "AF-PO-102", "Adresa": "Slovenská", "Lat": 48.9950, "Lon": 21.2420, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-PO-103", "Adresa": "Metodova", "Lat": 48.9980, "Lon": 21.2410, "Priorita_do_času": "", "Zóna": "Pešia"},
                {"ID_balíka": "AF-PO-104", "Adresa": "Jarková", "Lat": 48.9960, "Lon": 21.2380, "Priorita_do_času": "12:00", "Zóna": "Auto"},
            ],
            "Utorok": [
                {"ID_balíka": "AF-PO-201", "Adresa": "Arm. gen. Svobodu", "Lat": 48.9880, "Lon": 21.2650, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-PO-202", "Adresa": "Jurkovičova", "Lat": 48.9850, "Lon": 21.2680, "Priorita_do_času": "11:00", "Zóna": "Auto"},
                {"ID_balíka": "AF-PO-203", "Adresa": "Exnárova", "Lat": 48.9820, "Lon": 21.2700, "Priorita_do_času": "", "Zóna": "Auto"},
                {"ID_balíka": "AF-PO-204", "Adresa": "Vihorlatská", "Lat": 48.9890, "Lon": 21.2600, "Priorita_do_času": "14:00", "Zóna": "Auto"},
            ],
            "Streda": [],
            "Štvrtok": [],
            "Piatok": [],
        },
    }

for city in st.session_state.cities_data:
    for day in st.session_state.cities_data[city]:
        for pkg in st.session_state.cities_data[city][day]:
            pkg.setdefault("Doručené", False)
            pkg.setdefault("Zmazať", False)
            pkg.setdefault("Priorita_do_času", "")

# --- KRUHOVÉ SVG VLAJKY ---
FLAG_SVGS = {
    "sk": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><clipPath id="c"><circle cx="16" cy="16" r="16"/></clipPath><g clip-path="url(#c)"><rect width="32" height="11" fill="#FFF"/><rect y="11" width="32" height="10" fill="#0B4EA2"/><rect y="21" width="32" height="11" fill="#EE1C25"/><path d="M7 9h8v7c0 4-4 6-4 6s-4-2-4-6V9z" fill="#EE1C25" stroke="#FFF" stroke-width="1.2"/><path d="M11 10.5v8M9 13h4M8.5 15.5h5" stroke="#FFF" stroke-width="1.3"/></g></svg>',
    "en": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><clipPath id="c"><circle cx="16" cy="16" r="16"/></clipPath><g clip-path="url(#c)"><rect width="32" height="32" fill="#B22234"/><path d="M0 4h32M0 9h32M0 14h32M0 19h32M0 24h32M0 29h32" stroke="#FFF" stroke-width="2.4"/><rect width="17" height="17" fill="#3C3B6E"/><g fill="#FFF"><circle cx="4" cy="4" r="1"/><circle cx="8.5" cy="4" r="1"/><circle cx="13" cy="4" r="1"/><circle cx="6.2" cy="7" r="1"/><circle cx="10.8" cy="7" r="1"/><circle cx="4" cy="10" r="1"/><circle cx="8.5" cy="10" r="1"/><circle cx="13" cy="10" r="1"/><circle cx="6.2" cy="13" r="1"/><circle cx="10.8" cy="13" r="1"/></g></g></svg>',
    "cs": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><clipPath id="c"><circle cx="16" cy="16" r="16"/></clipPath><g clip-path="url(#c)"><rect width="32" height="16" fill="#FFF"/><rect y="16" width="32" height="16" fill="#D7141A"/><polygon points="0,0 17,16 0,32" fill="#11457E"/></g></svg>',
    "uk": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><clipPath id="c"><circle cx="16" cy="16" r="16"/></clipPath><g clip-path="url(#c)"><rect width="32" height="16" fill="#0057B7"/><rect y="16" width="32" height="16" fill="#FFD700"/></g></svg>',
}


def svg_to_data_uri(svg_str):
    encoded = base64.b64encode(svg_str.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{encoded}"


# --- NATÍVNY PREKLADOVÝ SLOVNÍK (SK / IN USA / CZ / UA) ---
TRANSLATIONS = {
    "sk": {
        "code": "SK",
        "menu_label": "SK Slovensko",
        "subtitle": "GLOBAL DELIVERY • SLOVAKIA NETWORK",
        "intro_tooltip": "Návrat na úvodnú obrazovku AEROFLUX",
        "profile_tooltip": "Účet a prihlásenie",
        "search_placeholder": "🔍 Vyhľadať ID balíka alebo adresu (napr. AF-KE-103, Hlavná)...",
        "search_no_res": "Pre výraz „{q}“ sa v sieti nenašla žiadna zásielka.",
        "search_jump": "Prejsť na trasu",
        "search_eta": "Predpokladané doručenie: ~{eta}",
        "search_delivered": "Stav: Doručené",
        "city": "Mesto",
        "day": "Deň",
        "zones": "Zóny",
        "only_sla": "Len expresné (SLA)",
        "days_map": {
            "Pondelok": "Pondelok",
            "Utorok": "Utorok",
            "Streda": "Streda",
            "Štvrtok": "Štvrtok",
            "Piatok": "Piatok",
        },
        "zones_map": {"Auto": "Auto", "Pešia": "Pešia"},
        "tab_dispatch": "Dispečing a Prehľad",
        "tab_create": "Vytvoriť trasu",
        "add_pkg_header": "Pridanie zásielok — {city} ({day})",
        "geo_desc": "Zadajte adresu v meste **{city}** pre okamžité zaradenie do trasy s prioritou EXPRES.",
        "geo_placeholder": "Zadajte ulicu a číslo v meste {city} (napr. Hlavná 10)",
        "btn_add_express": "Pridať expresnú zásielku",
        "spinner_geo": "Vyhľadávam súradnice v meste {city}...",
        "geo_success": "Zásielka {name} bola pridaná do dňa {day} ({city}).",
        "geo_not_found": "Adresu sa nepodarilo nájsť. Skúste iný zápis ulice.",
        "geo_err": "Chyba spojenia so službou Nominatim.",
        "geo_warn": "Najprv zadajte názov ulice a číslo.",
        "csv_header": "Import dát zo súboru CSV",
        "csv_upload": "Nahrať vlastný zoznam zásielok (CSV)",
        "route_overview": "Prehľad trasy: {city} — {day}",
        "met_remaining": "Zostávajúce balíky",
        "met_sla": "Expresné / SLA",
        "met_delivered": "Doručené",
        "met_km": "Zostávajúce km",
        "met_time": "Čas jazdy",
        "min_unit": "min",
        "schedule_header": "Harmonogram doručenia",
        "col_delivered": "Doručené",
        "col_delete": "Zmazať",
        "col_order": "Poradie",
        "col_id": "ID balíka",
        "col_addr": "Adresa",
        "col_sla": "SLA / Expres",
        "col_zone": "Zóna",
        "btn_csv": "Stiahnuť harmonogram (CSV)",
        "btn_gmaps": "Otvoriť trasu v Google Maps (Navigácia)",
        "empty_info": "Pre mesto {city} a deň {day} aktuálne nie sú k dispozícii žiadne balíky. Pridajte zásielky v záložke 'Vytvoriť trasu' alebo upravte zvolené filtre.",
        "map_header": "Mapa doručovania — {city}",
        "depot_label": "Depo AEROFLUX",
        "delivered_badge": "DORUČENÉ",
        "stop_label": "Zastávka",
        "route_tooltip": "Optimalizovaná trasa AEROFLUX",
        "support_title": "Podpora a pomoc",
        "auth_title": "Účet AEROFLUX",
        "auth_subtitle": "Prihláste sa do svojho dispečerského profilu",
        "auth_method_email": "Email a heslo",
        "auth_method_google": "Google účet",
        "auth_email_label": "E-mailová adresa",
        "auth_pass_label": "Heslo",
        "auth_btn_done": "Prihlásiť sa / Hotovo",
        "auth_google_desc": "Pripojte sa cez svoj Google účet jedným kliknutím:",
        "auth_google_input": "Google e-mail",
        "auth_btn_google": "Pokračovať cez Google",
        "auth_warn": "Zadajte prosím e-mail a heslo.",
        "auth_connected_as": "Pripojený účet",
        "auth_btn_back": "Späť na dispečing",
        "auth_btn_logout": "Odhlásiť sa",
    },
    "en": {
        "code": "IN",
        "menu_label": "IN USA",
        "subtitle": "GLOBAL DELIVERY • SLOVAKIA NETWORK",
        "intro_tooltip": "Return to AEROFLUX Home Screen",
        "profile_tooltip": "Account & Sign In",
        "search_placeholder": "🔍 Search package ID or address (e.g. AF-KE-103, Hlavná)...",
        "search_no_res": "No shipments found matching “{q}”.",
        "search_jump": "Go to Route",
        "search_eta": "Estimated delivery: ~{eta}",
        "search_delivered": "Status: Delivered",
        "city": "City",
        "day": "Day",
        "zones": "Zones",
        "only_sla": "Express only (SLA)",
        "days_map": {
            "Pondelok": "Monday",
            "Utorok": "Tuesday",
            "Streda": "Wednesday",
            "Štvrtok": "Thursday",
            "Piatok": "Friday",
        },
        "zones_map": {"Auto": "Car", "Pešia": "Walking"},
        "tab_dispatch": "Dispatch & Overview",
        "tab_create": "Create Route",
        "add_pkg_header": "Add Shipments — {city} ({day})",
        "geo_desc": "Enter a street address in **{city}** to immediately dispatch an EXPRESS priority package.",
        "geo_placeholder": "Enter street and number in {city} (e.g. Hlavná 10)",
        "btn_add_express": "Add Express Package",
        "spinner_geo": "Searching coordinates in {city}...",
        "geo_success": "Package {name} has been added to {day} ({city}).",
        "geo_not_found": "Address not found. Try a different street format.",
        "geo_err": "Connection error with Nominatim geocoding service.",
        "geo_warn": "Please enter a street name and number first.",
        "csv_header": "Import Data from CSV File",
        "csv_upload": "Upload custom shipment list (CSV)",
        "route_overview": "Route Overview: {city} — {day}",
        "met_remaining": "Remaining Packages",
        "met_sla": "Express / SLA",
        "met_delivered": "Delivered",
        "met_km": "Remaining km",
        "met_time": "Drive Time",
        "min_unit": "min",
        "schedule_header": "Delivery Schedule",
        "col_delivered": "Delivered",
        "col_delete": "Delete",
        "col_order": "Stop",
        "col_id": "Package ID",
        "col_addr": "Address",
        "col_sla": "SLA / Express",
        "col_zone": "Zone",
        "btn_csv": "Download Schedule (CSV)",
        "btn_gmaps": "Open Route in Google Maps (Navigation)",
        "empty_info": "No packages are currently scheduled for {city} on {day}. Add shipments in the 'Create Route' tab or adjust your filters.",
        "map_header": "Delivery Map — {city}",
        "depot_label": "AEROFLUX Depot",
        "delivered_badge": "DELIVERED",
        "stop_label": "Stop",
        "route_tooltip": "Optimized AEROFLUX Route",
        "support_title": "Support & Assistance",
        "auth_title": "AEROFLUX Account",
        "auth_subtitle": "Sign in to sync your dispatch profile",
        "auth_method_email": "Email & Password",
        "auth_method_google": "Google Account",
        "auth_email_label": "Email address",
        "auth_pass_label": "Password",
        "auth_btn_done": "Sign In / Done",
        "auth_google_desc": "Connect using your Google account in one click:",
        "auth_google_input": "Google Email",
        "auth_btn_google": "Continue with Google",
        "auth_warn": "Please enter your email and password.",
        "auth_connected_as": "Connected Account",
        "auth_btn_back": "Back to Dispatch",
        "auth_btn_logout": "Sign Out",
    },
    "cs": {
        "code": "CZ",
        "menu_label": "CZ Česko",
        "subtitle": "GLOBAL DELIVERY • SLOVAKIA NETWORK",
        "intro_tooltip": "Návrat na úvodní obrazovku AEROFLUX",
        "profile_tooltip": "Účet a přihlášení",
        "search_placeholder": "🔍 Vyhledat ID balíku nebo adresu (např. AF-KE-103, Hlavná)...",
        "search_no_res": "Pro výraz „{q}“ nebyla v síti nalezena žádná zásilka.",
        "search_jump": "Přejít na trasu",
        "search_eta": "Předpokládané doručení: ~{eta}",
        "search_delivered": "Stav: Doručeno",
        "city": "Město",
        "day": "Den",
        "zones": "Zóny",
        "only_sla": "Pouze expresní (SLA)",
        "days_map": {
            "Pondelok": "Pondělí",
            "Utorok": "Úterý",
            "Streda": "Středa",
            "Štvrtok": "Čtvrtek",
            "Piatok": "Pátek",
        },
        "zones_map": {"Auto": "Auto", "Pešia": "Pěší"},
        "tab_dispatch": "Dispečink a Přehled",
        "tab_create": "Vytvořit trasu",
        "add_pkg_header": "Přidání zásilek — {city} ({day})",
        "geo_desc": "Zadejte adresu ve městě **{city}** pro okamžité zařazení do trasy s prioritou EXPRES.",
        "geo_placeholder": "Zadejte ulici a číslo ve městě {city} (např. Hlavná 10)",
        "btn_add_express": "Přidat expresní zásilku",
        "spinner_geo": "Vyhledávám souřadnice ve městě {city}...",
        "geo_success": "Zásilka {name} byla přidána do dne {day} ({city}).",
        "geo_not_found": "Adresu se nepodařilo najít. Zkuste jiný zápis ulice.",
        "geo_err": "Chyba spojení se službou Nominatim.",
        "geo_warn": "Nejprve zadejte název ulice a číslo.",
        "csv_header": "Import dat ze souboru CSV",
        "csv_upload": "Nahrát vlastní seznam zásilek (CSV)",
        "route_overview": "Přehled trasy: {city} — {day}",
        "met_remaining": "Zbývající balíky",
        "met_sla": "Expresní / SLA",
        "met_delivered": "Doručeno",
        "met_km": "Zbývající km",
        "met_time": "Čas jízdy",
        "min_unit": "min",
        "schedule_header": "Harmonogram doručení",
        "col_delivered": "Doručeno",
        "col_delete": "Smazat",
        "col_order": "Pořadí",
        "col_id": "ID balíku",
        "col_addr": "Adresa",
        "col_sla": "SLA / Expres",
        "col_zone": "Zóna",
        "btn_csv": "Stáhnout harmonogram (CSV)",
        "btn_gmaps": "Otevřít trasu v Google Maps (Navigace)",
        "empty_info": "Pro město {city} a den {day} aktuálně nejsou k dispozici žádné balíky. Přidejte zásilky v záložce 'Vytvořit trasu' nebo upravte filtry.",
        "map_header": "Mapa doručování — {city}",
        "depot_label": "Depo AEROFLUX",
        "delivered_badge": "DORUČENO",
        "stop_label": "Zastávka",
        "route_tooltip": "Optimalizovaná trasa AEROFLUX",
        "support_title": "Podpora a pomoc",
        "auth_title": "Účet AEROFLUX",
        "auth_subtitle": "Přihlaste se do svého dispečerského profilu",
        "auth_method_email": "Email a heslo",
        "auth_method_google": "Google účet",
        "auth_email_label": "E-mailová adresa",
        "auth_pass_label": "Heslo",
        "auth_btn_done": "Přihlásit se / Hotovo",
        "auth_google_desc": "Připojte se přes svůj Google účet jedním kliknutím:",
        "auth_google_input": "Google e-mail",
        "auth_btn_google": "Pokračovat přes Google",
        "auth_warn": "Zadejte prosím e-mail a heslo.",
        "auth_connected_as": "Připojený účet",
        "auth_btn_back": "Zpět na dispečink",
        "auth_btn_logout": "Odhlásit se",
    },
    "uk": {
        "code": "UA",
        "menu_label": "UA Ukraine",
        "subtitle": "GLOBAL DELIVERY • SLOVAKIA NETWORK",
        "intro_tooltip": "Повернутися на головний екран AEROFLUX",
        "profile_tooltip": "Акаунт та вхід",
        "search_placeholder": "🔍 Пошук ID посилки або адреси (напр. AF-KE-103, Hlavná)...",
        "search_no_res": "За запитом «{q}» посилок у мережі не знайдено.",
        "search_jump": "Перейти до маршруту",
        "search_eta": "Орієнтовна доставка: ~{eta}",
        "search_delivered": "Статус: Доставлено",
        "city": "Місто",
        "day": "День",
        "zones": "Зони",
        "only_sla": "Лише експрес (SLA)",
        "days_map": {
            "Pondelok": "Понеділок",
            "Utorok": "Вівторок",
            "Streda": "Середа",
            "Štvrtok": "Четвер",
            "Piatok": "П'ятниця",
        },
        "zones_map": {"Auto": "Авто", "Pešia": "Піша"},
        "tab_dispatch": "Диспетчеринг та Огляд",
        "tab_create": "Створити маршрут",
        "add_pkg_header": "Додавання посилок — {city} ({day})",
        "geo_desc": "Введіть адресу в місті **{city}** для миттєвого додавання у маршрут із пріоритетом ЕКСПРЕС.",
        "geo_placeholder": "Введіть вулицю та номер у місті {city} (напр. Hlavná 10)",
        "btn_add_express": "Додати експрес-посилку",
        "spinner_geo": "Пошук координат у місті {city}...",
        "geo_success": "Посилку {name} додано на {day} ({city}).",
        "geo_not_found": "Адресу не знайдено. Спробуйте інший запис вулиці.",
        "geo_err": "Помилка з'єднання із сервісом Nominatim.",
        "geo_warn": "Спочатку введіть назву вулиці та номер.",
        "csv_header": "Імпорт даних із файлу CSV",
        "csv_upload": "Завантажити власний список посилок (CSV)",
        "route_overview": "Огляд маршруту: {city} — {day}",
        "met_remaining": "Залишилось посилок",
        "met_sla": "Експрес / SLA",
        "met_delivered": "Доставлено",
        "met_km": "Залишилось км",
        "met_time": "Час у дорозі",
        "min_unit": "хв",
        "schedule_header": "Графік доставки",
        "col_delivered": "Доставлено",
        "col_delete": "Видалити",
        "col_order": "Черга",
        "col_id": "ID посилки",
        "col_addr": "Адреса",
        "col_sla": "SLA / Експрес",
        "col_zone": "Зона",
        "btn_csv": "Завантажити графік (CSV)",
        "btn_gmaps": "Відкрити маршрут у Google Maps (Навігація)",
        "empty_info": "Для міста {city} на день {day} наразі немає посилок. Додайте відправлення у вкладці «Створити маршрут» або змініть фільтри.",
        "map_header": "Карта доставки — {city}",
        "depot_label": "Депо AEROFLUX",
        "delivered_badge": "ДОСТАВЛЕНО",
        "stop_label": "Зупинка",
        "route_tooltip": "Оптимізований маршрут AEROFLUX",
        "support_title": "Підтримка та допомога",
        "auth_title": "Акаунт AEROFLUX",
        "auth_subtitle": "Увійдіть у свій диспетчерський профіль",
        "auth_method_email": "Email та пароль",
        "auth_method_google": "Акаунт Google",
        "auth_email_label": "Електронна пошта",
        "auth_pass_label": "Пароль",
        "auth_btn_done": "Увійти / Готово",
        "auth_google_desc": "Підключіться через акаунт Google в один клік:",
        "auth_google_input": "Google пошта",
        "auth_btn_google": "Продовжити через Google",
        "auth_warn": "Будь ласка, введіть пошту та пароль.",
        "auth_connected_as": "Підключений акаунт",
        "auth_btn_back": "Назад до диспетчерингу",
        "auth_btn_logout": "Вийти з акаунту",
    },
}

T = TRANSLATIONS[st.session_state.lang]

DEPOTS = {
    "Košice": [48.6631, 21.2355],
    "Bratislava": [48.1698, 17.1961],
    "Nitra": [48.3370, 18.0820],
    "Prešov": [48.9600, 21.2750],
}

MAP_CENTERS = {
    "Košice": [48.7100, 21.2500],
    "Bratislava": [48.1486, 17.1077],
    "Nitra": [48.3100, 18.0800],
    "Prešov": [48.9900, 21.2400],
}

CONTOUR_PATH_D = (
    "M 292,112 C 335,235 435,355 562,408 "
    "L 612,338 L 678,295 L 765,295 L 875,248 L 1015,274 L 1135,295 "
    "L 1275,315 L 1378,356 L 1362,446 L 1315,526 L 1346,626 L 1265,666 "
    "L 1055,636 L 865,636 L 685,646 L 535,726 L 415,706 L 334,586 "
    "L 354,536 L 274,446 L 290,390 C 260,310 264,198 292,112 Z"
)

EAGLE_LOGO_SVG = '<svg width="46" height="46" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M16 12C24 34 45 48 76 52C52 54 30 44 16 12Z" fill="#FF7A00"/><path d="M10 30C23 49 48 59 80 60C51 64 25 55 10 30Z" fill="#FF9100"/><path d="M18 52C36 60 58 62 84 56C63 67 39 67 18 52Z" fill="#29B6F6"/><path d="M24 68C45 71 68 66 88 57C81 69 65 78 46 79C34 80 27 74 24 68Z" fill="#1E88E5"/><path d="M32 82C51 84 70 78 84 69C75 82 58 90 42 89C36 88 33 85 32 82Z" fill="#38BDF8"/></svg>'

NEON_PERSON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#38BDF8" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="7" r="4"/><path d="M5 20c0-3.8 3.1-6.5 7-6.5s7 2.7 7 6.5H5z"/></svg>'

SOCIAL_ICONS_SVG = (
    '<div class="social-row">'
    '<span class="social-icon" title="TikTok"><svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-5.2 1.74 2.89 2.89 0 0 1 2.31-4.64 2.93 2.93 0 0 1 .88.13V9.4a6.84 6.84 0 0 0-1-.05A6.33 6.33 0 0 0 5 20.1a6.34 6.34 0 0 0 10.86-4.43v-7a8.16 8.16 0 0 0 4.77 1.52v-3.4a4.85 4.85 0 0 1-1-.1z"/></svg></span>'
    '<span class="social-icon" title="Instagram"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/></svg></span>'
    '<span class="social-icon" title="Twitter / X"><svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg></span>'
    '<span class="social-icon" title="Facebook"><svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg></span>'
    '</div>'
)


# --- POMOCNÉ FUNKCIE PRE VÝPOČET TRÁS A ODHADOVANÉHO ČASU DORUČENIA (ETA) ---
def haversine(lat1, lon1, lat2, lon2):
    radius_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius_km * c


def get_closest_package(current_loc, df_unvisited):
    min_dist = float("inf")
    closest_idx = None
    for idx, row in df_unvisited.iterrows():
        dist = math.hypot(
            current_loc[0] - float(row["Lat"]),
            current_loc[1] - float(row["Lon"]),
        )
        if dist < min_dist:
            min_dist = dist
            closest_idx = idx
    return closest_idx


def process_group(group_df, loc, final_order, route_coords):
    unvisited = group_df.copy()
    while not unvisited.empty:
        idx = get_closest_package(loc, unvisited)
        row = unvisited.loc[idx]
        final_order.append(row["ID_balíka"])
        loc = [float(row["Lat"]), float(row["Lon"])]
        route_coords.append(loc)
        unvisited = unvisited.drop(idx)
    return loc


def compute_city_day_etas(city_name, day_name):
    raw_list = st.session_state.cities_data.get(city_name, {}).get(day_name, [])
    undelivered = [p for p in raw_list if not p.get("Doručené", False)]
    if not undelivered:
        return {}

    df_u = pd.DataFrame(undelivered)
    df_u["Priorita_do_času"] = df_u["Priorita_do_času"].fillna("")

    depot = DEPOTS[city_name]
    ordered_ids = []
    coords_seq = [depot]

    loc = depot
    prio_df = df_u[df_u["Priorita_do_času"].astype(str).str.strip() != ""]
    loc = process_group(prio_df, loc, ordered_ids, coords_seq)

    pesia_df = df_u[
        (df_u["Priorita_do_času"].astype(str).str.strip() == "")
        & (df_u["Zóna"] == "Pešia")
    ]
    loc = process_group(pesia_df, loc, ordered_ids, coords_seq)

    auto_df = df_u[
        (df_u["Priorita_do_času"].astype(str).str.strip() == "")
        & (df_u["Zóna"] == "Auto")
    ]
    process_group(auto_df, loc, ordered_ids, coords_seq)

    eta_map = {}
    total_minutes = 8 * 60
    for i, pkg_id in enumerate(ordered_ids):
        p1 = coords_seq[i]
        p2 = coords_seq[i + 1]
        road_km = haversine(p1[0], p1[1], p2[0], p2[1]) * 1.35
        travel_min = (road_km / 32.0) * 60.0
        stop_min = 6.0
        total_minutes += travel_min + stop_min

        hh = int(total_minutes // 60) % 24
        mm = int(round(total_minutes % 60))
        if mm == 60:
            hh = (hh + 1) % 24
            mm = 0
        eta_map[pkg_id] = f"{hh:02d}:{mm:02d}"

    return eta_map


def get_route_data(coords):
    if not coords or len(coords) < 2:
        return 0.0, 0.0, coords or []

    coords_str = ";".join([f"{lon},{lat}" for lat, lon in coords])
    osrm_url = (
        f"http://router.project-osrm.org/route/v1/driving/{coords_str}"
        "?overview=full&geometries=geojson"
    )

    try:
        response = requests.get(osrm_url, timeout=6)
        data = response.json()
        if data.get("code") == "Ok" and data.get("routes"):
            route_data = data["routes"][0]
            dist_km = float(route_data["distance"]) / 1000.0
            dur_min = float(route_data["duration"]) / 60.0
            geom = [[c[1], c[0]] for c in route_data["geometry"]["coordinates"]]
            return dist_km, dur_min, geom
    except Exception:
        pass

    dist_km = sum(
        haversine(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
        for i in range(len(coords) - 1)
    )
    return dist_km, 0.0, coords


def build_google_maps_url(coords):
    if not coords or len(coords) < 2:
        return "https://www.google.com/maps"

    origin_str = f"{coords[0][0]},{coords[0][1]}"
    destination_str = f"{coords[-1][0]},{coords[-1][1]}"
    params = {
        "api": "1",
        "origin": origin_str,
        "destination": destination_str,
        "travelmode": "driving",
    }
    if len(coords) > 2:
        waypoints_str = "|".join([f"{lat},{lon}" for lat, lon in coords[1:-1]])
        params["waypoints"] = waypoints_str

    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(
        params, safe=",|:"
    )


def build_packages_dataframe(raw_records):
    if not raw_records:
        return pd.DataFrame(columns=PACKAGE_COLUMNS)

    df = pd.DataFrame(raw_records)
    if "Priorita_do_času" not in df.columns:
        df["Priorita_do_času"] = ""
    else:
        df["Priorita_do_času"] = df["Priorita_do_času"].fillna("")

    if "Doručené" not in df.columns:
        df["Doručené"] = False
    else:
        df["Doručené"] = df["Doručené"].fillna(False).astype(bool)

    if "Zmazať" not in df.columns:
        df["Zmazať"] = False
    else:
        df["Zmazať"] = df["Zmazať"].fillna(False).astype(bool)

    for col in PACKAGE_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    return df[PACKAGE_COLUMNS]


@st.cache_data(show_spinner=False)
def prepare_transparent_cutout(file_path):
    if HAS_PIL:
        try:
            img = Image.open(file_path).convert("RGBA")
            img.thumbnail((1600, 900))
            pixels = img.getdata()
            cleaned = []
            for r, g, b, a in pixels:
                brightness = max(r, g, b)
                if brightness < 18:
                    cleaned.append((0, 0, 0, 0))
                elif brightness < 38:
                    alpha = int(((brightness - 18) / 20.0) * 255)
                    cleaned.append((r, g, b, alpha))
                else:
                    cleaned.append((r, g, b, a))
            img.putdata(cleaned)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
            return f"data:image/png;base64,{encoded}"
        except Exception:
            pass

    ext = os.path.splitext(file_path)[1].lower()
    mime = "image/jpeg" if ext in (".jpg", ".jpeg", ".jfif") else "image/png"
    with open(file_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def find_hero_image_uri():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cwd_dir = os.getcwd()
    home_dir = os.path.expanduser("~")
    search_dirs = [
        base_dir,
        cwd_dir,
        os.path.join(home_dir, "Downloads"),
        os.path.join(home_dir, "Desktop"),
        os.path.join(home_dir, "Pictures"),
    ]
    valid_exts = (".png", ".jpg", ".jpeg", ".jfif", ".webp")

    for folder in search_dirs:
        if not os.path.isdir(folder):
            continue
        for pat in ["*q3ma61*", "*aeroflux*", "*AEROFLUX*", "*logo*"]:
            for path in glob.glob(os.path.join(folder, pat)):
                if os.path.isfile(path) and path.lower().endswith(valid_exts):
                    return prepare_transparent_cutout(path)

    for folder in [base_dir, cwd_dir]:
        if not os.path.isdir(folder):
            continue
        for pat in ["*.jfif", "*.png", "*.jpg", "*.jpeg", "*.webp"]:
            for path in glob.glob(os.path.join(folder, pat)):
                if os.path.isfile(path):
                    return prepare_transparent_cutout(path)

    return None


def jump_to_route(target_city, target_day):
    st.session_state.city_select = target_city
    st.session_state.day_select = target_day
    st.session_state.global_search_input = ""
    st.session_state.page = "main"


# ==========================================
# STRÁNKA 1: ÚVODNÁ OBRAZOVKA (FULLSCREEN 100VH + VYREZANÝ OBRYS)
# ==========================================
if st.session_state.page == "intro":
    st.markdown("""<style>
#MainMenu, header, footer, [data-testid="stSidebar"] {display: none !important;}
html, body, [data-testid="stAppViewContainer"], .stApp {
    height: 100vh !important;
    max-height: 100vh !important;
    overflow: hidden !important;
    margin: 0 !important;
    padding: 0 !important;
    background: radial-gradient(circle at 50% 50%, #0A1424 0%, #030406 72%) !important;
}
[data-testid="stMainBlockContainer"], .block-container {
    height: 100vh !important;
    max-height: 100vh !important;
    max-width: 100vw !important;
    padding: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}
.fullscreen-stage {
    width: 100vw;
    height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    user-select: none;
}
.contour-link {
    display: flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
    text-decoration: none !important;
}
.contour-svg {
    width: 92vw;
    max-width: 1320px;
    max-height: 88vh;
    height: auto;
    overflow: visible;
    pointer-events: none;
    transition: transform 0.28s ease, filter 0.28s ease;
    filter: drop-shadow(0 0 14px rgba(56, 189, 248, 0.22));
}
.contour-hitbox {
    fill: rgba(56, 189, 248, 0.0);
    stroke: rgba(56, 189, 248, 0.0);
    stroke-width: 3.5;
    pointer-events: all;
    cursor: pointer;
    transition: fill 0.25s ease, stroke 0.25s ease;
}
.contour-link:hover .contour-svg {
    transform: scale(1.022);
    filter: drop-shadow(0 0 24px rgba(56, 189, 248, 0.65)) drop-shadow(0 0 16px rgba(255, 122, 0, 0.5));
}
.contour-link:hover .contour-hitbox {
    fill: rgba(56, 189, 248, 0.05);
    stroke: rgba(56, 189, 248, 0.55);
}
</style>""", unsafe_allow_html=True)

    hero_uri = find_hero_image_uri()

    if hero_uri:
        svg_inner = (
            f'<image href="{hero_uri}" x="0" y="0" width="1600" height="900" '
            f'preserveAspectRatio="xMidYMid meet" style="pointer-events: none;" />'
            f'<path class="contour-hitbox" d="{CONTOUR_PATH_D}" />'
        )
    else:
        svg_inner = (
            f'<path d="{CONTOUR_PATH_D}" fill="#0A1424" stroke="#38BDF8" stroke-width="3" style="pointer-events:none;" />'
            '<path d="M292,112 C345,250 455,365 595,412 C445,425 320,340 292,112 Z" fill="#FF7A00" style="pointer-events:none;" />'
            '<path d="M265,245 C330,365 455,445 615,465 C450,485 315,410 265,245 Z" fill="#FF9100" style="pointer-events:none;" />'
            '<path d="M280,390 C375,470 500,505 645,495 C505,545 360,515 280,390 Z" fill="#29B6F6" style="pointer-events:none;" />'
            '<text x="895" y="455" text-anchor="middle" fill="#E8F8FF" font-family="Segoe UI, Arial, sans-serif" font-size="94" font-weight="800" letter-spacing="8" style="pointer-events:none;">AEROFLUX</text>'
            '<text x="895" y="530" text-anchor="middle" fill="#FF7A00" font-family="Segoe UI, Arial, sans-serif" font-size="42" font-weight="700" letter-spacing="7" style="pointer-events:none;">GLOBAL DELIVERY</text>'
            f'<path class="contour-hitbox" d="{CONTOUR_PATH_D}" />'
        )

    st.markdown(
        f'<div class="fullscreen-stage"><a href="?start=1" target="_self" class="contour-link" title="AEROFLUX"><svg class="contour-svg" viewBox="0 0 1600 900" xmlns="http://www.w3.org/2000/svg">{svg_inner}</svg></a></div>',
        unsafe_allow_html=True,
    )
    st.stop()


# ==========================================
# SPOLOČNÉ CSS PRE STRÁNKU 2 A STRÁNKU 3
# ==========================================
active_flag_uri = svg_to_data_uri(FLAG_SVGS[st.session_state.lang])
neon_person_uri = svg_to_data_uri(NEON_PERSON_SVG)

st.markdown(f"""<style>
#MainMenu, header, footer, [data-testid="stSidebar"], [data-testid="stToolbar"], .stAppDeployButton {{
    display: none !important;
}}

.stApp {{
    background-color: #030406;
    background-image: radial-gradient(circle at 50% 0%, #0A1424 0%, #030406 65%);
    color: #E8F8FF;
    font-family: 'Inter', 'Segoe UI', sans-serif;
}}

/* Plná šírka obrazovky, jemne stiahnuté zhora a zdola */
[data-testid="stMainBlockContainer"], .block-container {{
    max-width: 100% !important;
    padding-left: 2.2rem !important;
    padding-right: 2.2rem !important;
    padding-top: 1.05rem !important;
    padding-bottom: 1.1rem !important;
}}

hr {{
    margin-top: 0.65rem !important;
    margin-bottom: 0.75rem !important;
    border-color: #1E3A5F !important;
}}

/* Čistá horizontálna firemná výveska bez rámčekov */
.aeroflux-brand-clean {{
    display: inline-flex !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 13px !important;
    text-decoration: none !important;
    border: none !important;
    background: transparent !important;
    transition: transform 0.2s ease, filter 0.2s ease;
}}

.aeroflux-brand-clean:hover {{
    transform: translateY(-1px);
    filter: drop-shadow(0 0 14px rgba(56, 189, 248, 0.45));
}}

.aeroflux-name {{
    font-size: 1.62rem;
    font-weight: 800;
    letter-spacing: 3.1px;
    color: #E8F8FF;
    line-height: 1.05;
    text-shadow: 0 0 16px rgba(41, 182, 246, 0.45);
}}

.aeroflux-sub {{
    font-size: 0.70rem;
    font-weight: 700;
    letter-spacing: 2.6px;
    color: #FF7A00;
    text-transform: uppercase;
    margin-top: 3px;
}}

/* Symetricky vycentrovaný globálny vyhľadávač v hornej lište */
.st-key-global_search_input {{
    max-width: 560px !important;
    margin: 0 auto !important;
}}

.st-key-global_search_input input {{
    background-color: rgba(10, 20, 36, 0.88) !important;
    border: 1px solid rgba(56, 189, 248, 0.42) !important;
    border-radius: 999px !important;
    color: #E8F8FF !important;
    padding: 0.48rem 1.15rem !important;
    font-size: 0.88rem !important;
    box-shadow: 0 0 14px rgba(56, 189, 248, 0.14) !important;
    transition: all 0.2s ease !important;
}}

.st-key-global_search_input input:focus {{
    border-color: #38BDF8 !important;
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.38) !important;
}}

.st-key-global_search_input input::placeholder {{
    color: #7C93B0 !important;
}}

.search-result-card {{
    background: rgba(10, 20, 36, 0.94);
    border: 1px solid rgba(56, 189, 248, 0.38);
    border-radius: 10px;
    padding: 9px 14px;
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 0.86rem;
}}

.eta-pill {{
    display: inline-block;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.42);
    color: #38BDF8;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 0.79rem;
    font-weight: 700;
    margin-left: 8px;
}}

.delivered-pill {{
    display: inline-block;
    background: rgba(34, 197, 94, 0.14);
    border: 1px solid rgba(34, 197, 94, 0.4);
    color: #4ADE80;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 0.79rem;
    font-weight: 700;
    margin-left: 8px;
}}

/* Bezrámčekový prepínač jazykov (kruhová vlajka + neónovo modrý kód) */
[data-testid="stPopoverButton"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #38BDF8 !important;
    padding: 6px !important;
    min-height: 48px !important;
    transition: transform 0.2s ease, filter 0.2s ease !important;
}}

[data-testid="stPopoverButton"]:hover {{
    background: transparent !important;
    border: none !important;
    transform: scale(1.04);
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.65));
}}

[data-testid="stPopoverButton"] svg {{
    display: none !important;
}}

[data-testid="stPopoverButton"] p {{
    color: #38BDF8 !important;
    font-size: 1.04rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.9px !important;
    display: inline-flex !important;
    align-items: center !important;
    margin: 0 !important;
    text-shadow: 0 0 10px rgba(56, 189, 248, 0.4);
}}

[data-testid="stPopoverButton"] p::before {{
    content: "";
    display: inline-block;
    width: 23px;
    height: 23px;
    border-radius: 50%;
    margin-right: 8px;
    background-image: url("{active_flag_uri}");
    background-size: cover;
    background-position: center;
    box-shadow: 0 0 6px rgba(56, 189, 248, 0.35);
}}

/* Vyťahovacie menu jazykov: malé, tmavé, bez ikon a bez oranžových štvorčekov, len neónovo modrý text */
[data-testid="stPopoverBody"],
[data-baseweb="popover"] > div {{
    background-color: #070E1A !important;
    border: 1px solid rgba(56, 189, 248, 0.45) !important;
    border-radius: 10px !important;
    padding: 4px 6px !important;
    min-width: 155px !important;
    max-width: 175px !important;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.75), 0 0 14px rgba(56, 189, 248, 0.2) !important;
}}

[data-testid="stPopoverBody"] .stButton>button,
[data-baseweb="popover"] .stButton>button {{
    background: transparent !important;
    background-image: none !important;
    border: none !important;
    box-shadow: none !important;
    color: #38BDF8 !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.5px !important;
    padding: 5px 8px !important;
    min-height: 30px !important;
    height: 30px !important;
    justify-content: flex-start !important;
    text-align: left !important;
    border-radius: 6px !important;
    text-shadow: 0 0 8px rgba(56, 189, 248, 0.35) !important;
}}

[data-testid="stPopoverBody"] .stButton>button::before,
[data-baseweb="popover"] .stButton>button::before {{
    content: none !important;
    display: none !important;
}}

[data-testid="stPopoverBody"] .stButton>button p,
[data-baseweb="popover"] .stButton>button p {{
    display: block !important;
    color: #38BDF8 !important;
}}

[data-testid="stPopoverBody"] .stButton>button:hover,
[data-baseweb="popover"] .stButton>button:hover {{
    background: rgba(56, 189, 248, 0.12) !important;
    color: #E8F8FF !important;
    box-shadow: none !important;
}}

[data-testid="stPopoverBody"] [data-testid="stVerticalBlock"] {{
    gap: 2px !important;
}}

/* Bezrámčekové neónovo modré tlačidlo profilu vpravo hore (44x44 px) */
.st-key-profile_icon_btn button {{
    background: transparent !important;
    background-image: none !important;
    border: none !important;
    box-shadow: none !important;
    padding: 2px !important;
    min-height: 48px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    transition: transform 0.2s ease, filter 0.2s ease !important;
}}

.st-key-profile_icon_btn button::before {{
    content: "";
    display: inline-block;
    width: 44px;
    height: 44px;
    background-image: url("{neon_person_uri}");
    background-size: contain;
    background-repeat: no-repeat;
    background-position: center;
    filter: drop-shadow(0 0 9px rgba(56, 189, 248, 0.78));
}}

.st-key-profile_icon_btn button:hover {{
    background: transparent !important;
    border: none !important;
    transform: scale(1.09);
    filter: drop-shadow(0 0 15px rgba(56, 189, 248, 0.98));
}}

.st-key-profile_icon_btn button p {{
    display: none !important;
}}

.logged-badge {{
    font-size: 0.76rem;
    color: #38BDF8;
    font-weight: 600;
    text-align: right;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}

/* Štandardné tlačidlá akcií */
.stButton>button {{
    background: linear-gradient(135deg, #FF7A00 0%, #D84315 100%);
    color: #FFFFFF;
    border: 1px solid #FF9100;
    border-radius: 7px;
    font-weight: 700;
    letter-spacing: 0.5px;
    transition: all 0.2s ease;
}}

.stButton>button:hover {{
    background: linear-gradient(135deg, #FF9100 0%, #FF7A00 100%);
    color: #FFFFFF;
    box-shadow: 0 0 18px rgba(255, 122, 0, 0.4);
}}

.stDownloadButton>button,
[data-testid="stLinkButton"]>a {{
    background-color: #0A1424 !important;
    color: #E8F8FF !important;
    border: 1px solid #1E88E5 !important;
    border-radius: 7px !important;
    font-weight: 600 !important;
    text-decoration: none !important;
    transition: all 0.2s ease !important;
}}

.stDownloadButton>button:hover,
[data-testid="stLinkButton"]>a:hover {{
    background-color: #1565C0 !important;
    border-color: #38BDF8 !important;
    color: #FFFFFF !important;
    box-shadow: 0 0 16px rgba(41, 182, 246, 0.35) !important;
}}

[data-testid="stMetric"] {{
    background-color: #0A1424;
    border: 1px solid #1E3A5F;
    border-radius: 9px;
    padding: 12px 15px;
}}

.stTabs [data-baseweb="tab-list"] {{
    background-color: #0A1424;
    border: 1px solid #1E3A5F;
    border-radius: 8px;
    padding: 4px;
    gap: 6px;
}}

.stTabs [data-baseweb="tab"] {{
    color: #94A3B8;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: 600;
}}

.stTabs [aria-selected="true"] {{
    background-color: #1565C0 !important;
    color: #FFFFFF !important;
    border-bottom: 2px solid #FF7A00 !important;
}}

/* Neónovo modrý rámik so zaoblenými rohmi okolo mapy */
iframe[title="streamlit_folium.st_folium"] {{
    border: 2px solid #38BDF8 !important;
    border-radius: 16px !important;
    box-shadow: 0 0 22px rgba(56, 189, 248, 0.35), 0 0 8px rgba(41, 182, 246, 0.25) !important;
    overflow: hidden !important;
}}

/* Kompaktný jemný neónový blok podpory a sociálnych sietí */
.aeroflux-soft-footer {{
    max-width: 340px;
    margin: 18px auto 2px auto;
    padding: 12px 18px;
    background: radial-gradient(circle at 50% 0%, rgba(18, 42, 76, 0.55) 0%, rgba(5, 10, 18, 0.35) 100%);
    border-radius: 16px;
    box-shadow: 0 0 24px rgba(56, 189, 248, 0.14);
    text-align: center;
}}

.support-label {{
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 1.4px;
    color: #94A3B8;
    margin-bottom: 3px;
}}

.support-email {{
    font-size: 0.88rem;
    font-weight: 600;
    color: #38BDF8 !important;
    text-decoration: none;
}}

.support-email:hover {{
    color: #FF7A00 !important;
}}

.social-row {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 15px;
    margin-top: 10px;
}}

.social-icon {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    border-radius: 9px;
    background-color: rgba(14, 28, 50, 0.7);
    color: #E8F8FF;
    box-shadow: 0 0 10px rgba(56, 189, 248, 0.15);
    transition: all 0.2s ease;
}}

.social-icon:hover {{
    color: #38BDF8;
    box-shadow: 0 0 14px rgba(56, 189, 248, 0.45);
    transform: translateY(-2px);
}}

/* Karta prihlásenia na 3. stránke */
.auth-card-header {{
    text-align: center;
    padding: 12px 0 8px 0;
}}

.auth-title {{
    font-size: 1.5rem;
    font-weight: 800;
    letter-spacing: 2px;
    color: #E8F8FF;
    margin-top: 8px;
}}

.auth-sub {{
    font-size: 0.86rem;
    color: #94A3B8;
    margin-top: 3px;
}}
</style>""", unsafe_allow_html=True)


# --- SPOLOČNÁ SYMETRICKÁ HORNÁ LIŠTA ---
def render_top_navbar():
    user_acc = st.session_state.user_account
    is_main_page = st.session_state.page == "main"

    # Symetrická mriežka 3.0 (vľavo) — 4.0 (stred) — 3.0 (vpravo) pre presné vycentrovanie vyhľadávania
    hdr_left, hdr_mid, hdr_right = st.columns([3.0, 4.0, 3.0], vertical_alignment="center")

    with hdr_left:
        # Na stránke prihlásenia (auth) je logo skryté
        if is_main_page:
            st.markdown(
                f'<a href="?intro=1" target="_self" class="aeroflux-brand-clean" title="{T["intro_tooltip"]}">{EAGLE_LOGO_SVG}<div><div class="aeroflux-name">AEROFLUX</div><div class="aeroflux-sub">{T["subtitle"]}</div></div></a>',
                unsafe_allow_html=True,
            )

    search_q = ""
    with hdr_mid:
        if is_main_page:
            search_q = st.text_input(
                "Global Search",
                placeholder=T["search_placeholder"],
                label_visibility="collapsed",
                key="global_search_input",
            )

    with hdr_right:
        if user_acc:
            _, r_email, r_lang, r_user = st.columns(
                [0.35, 1.55, 0.55, 0.55], vertical_alignment="center"
            )
            with r_email:
                st.markdown(
                    f'<div class="logged-badge">● {user_acc["email"]}</div>',
                    unsafe_allow_html=True,
                )
        else:
            _, r_lang, r_user = st.columns(
                [1.9, 0.55, 0.55], vertical_alignment="center"
            )

        with r_lang:
            with st.popover(T["code"]):
                for lang_code in ["sk", "en", "cs", "uk"]:
                    if st.button(
                        TRANSLATIONS[lang_code]["menu_label"],
                        key=f"set_lang_{lang_code}",
                        use_container_width=True,
                    ):
                        st.session_state.lang = lang_code
                        st.rerun()

        with r_user:
            if st.button(" ", key="profile_icon_btn", help=T["profile_tooltip"]):
                st.session_state.page = "main" if st.session_state.page == "auth" else "auth"
                st.rerun()

    # Výsledky globálneho vyhľadávania symetricky vycentrované pod vyhľadávacím poľom
    if is_main_page and search_q and search_q.strip():
        q_low = search_q.strip().lower()
        matches = []
        for c_name, c_days in st.session_state.cities_data.items():
            for d_name, pkgs in c_days.items():
                for p in pkgs:
                    if (
                        q_low in str(p.get("ID_balíka", "")).lower()
                        or q_low in str(p.get("Adresa", "")).lower()
                    ):
                        matches.append((c_name, d_name, p))

        _, res_center, _ = st.columns([2.2, 5.6, 2.2])
        with res_center:
            if matches:
                eta_cache = {}
                for idx, (m_city, m_day, m_pkg) in enumerate(matches[:5]):
                    if (m_city, m_day) not in eta_cache:
                        eta_cache[(m_city, m_day)] = compute_city_day_etas(m_city, m_day)

                    r_col1, r_col2 = st.columns([4.4, 1.2], vertical_alignment="center")
                    is_deliv = bool(m_pkg.get("Doručené", False))
                    status_dot = "✅" if is_deliv else "🟠"
                    sla_val = str(m_pkg.get("Priorita_do_času", "")).strip()
                    sla_tag = (
                        f" • <b style='color:#FF7A00;'>SLA {sla_val}</b>"
                        if sla_val
                        else ""
                    )

                    if is_deliv:
                        time_badge = f'<span class="delivered-pill">{T["search_delivered"]}</span>'
                    else:
                        est_time = eta_cache[(m_city, m_day)].get(m_pkg["ID_balíka"], "08:30")
                        time_badge = (
                            f'<span class="eta-pill">🕒 {T["search_eta"].format(eta=est_time)}</span>'
                        )

                    day_lbl = T["days_map"].get(m_day, m_day)
                    with r_col1:
                        st.markdown(
                            f'<div class="search-result-card">'
                            f'<span>{status_dot} <b style="color:#38BDF8;">{m_pkg["ID_balíka"]}</b> — {m_pkg["Adresa"]}{sla_tag}{time_badge}</span>'
                            f'<span style="color:#94A3B8; font-size:0.8rem;">{m_city} • {day_lbl}</span>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    with r_col2:
                        st.button(
                            T["search_jump"],
                            key=f"jump_btn_{idx}_{m_pkg['ID_balíka']}",
                            on_click=jump_to_route,
                            args=(m_city, m_day),
                            use_container_width=True,
                        )
            else:
                st.info(T["search_no_res"].format(q=search_q.strip()))


def render_bottom_footer():
    st.markdown(
        f'<div class="aeroflux-soft-footer">'
        f'<div class="support-label">{T["support_title"]}</div>'
        f'<a href="mailto:artem.onisimov@student.tuke.sk" class="support-email">artem.onisimov@student.tuke.sk</a>'
        f'{SOCIAL_ICONS_SVG}'
        f'</div>',
        unsafe_allow_html=True,
    )


# ==========================================
# STRÁNKA 3: ÚČET A PRIHLÁSENIE (GOOGLE / EMAIL)
# ==========================================
if st.session_state.page == "auth":
    render_top_navbar()
    st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)

    _, auth_col, _ = st.columns([1.2, 1.6, 1.2])
    with auth_col:
        st.markdown(
            f'<div class="auth-card-header">'
            f'{NEON_PERSON_SVG}'
            f'<div class="auth-title">{T["auth_title"]}</div>'
            f'<div class="auth-sub">{T["auth_subtitle"]}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        if st.session_state.user_account is not None:
            acc = st.session_state.user_account
            st.success(f"{T['auth_connected_as']}: **{acc['email']}** ({acc['provider']})")

            c1, c2 = st.columns(2)
            with c1:
                if st.button(T["auth_btn_back"], use_container_width=True):
                    st.session_state.page = "main"
                    st.rerun()
            with c2:
                if st.button(T["auth_btn_logout"], use_container_width=True):
                    st.session_state.user_account = None
                    st.rerun()
        else:
            auth_mode = st.radio(
                "Method",
                [T["auth_method_email"], T["auth_method_google"]],
                horizontal=True,
                label_visibility="collapsed",
            )

            st.markdown("<div style='margin-top: 8px;'></div>", unsafe_allow_html=True)

            if auth_mode == T["auth_method_email"]:
                email_input = st.text_input(
                    T["auth_email_label"],
                    placeholder="artem.onisimov@student.tuke.sk",
                )
                pass_input = st.text_input(
                    T["auth_pass_label"],
                    type="password",
                    placeholder="••••••••",
                )

                b1, b2 = st.columns([1.5, 1])
                with b1:
                    if st.button(T["auth_btn_done"], use_container_width=True):
                        if email_input.strip() and pass_input.strip():
                            st.session_state.user_account = {
                                "email": email_input.strip(),
                                "provider": "Email",
                            }
                            st.session_state.page = "main"
                            st.rerun()
                        else:
                            st.warning(T["auth_warn"])
                with b2:
                    if st.button(T["auth_btn_back"], use_container_width=True):
                        st.session_state.page = "main"
                        st.rerun()
            else:
                st.markdown(
                    f"<p style='color:#94A3B8; font-size:0.86rem;'>{T['auth_google_desc']}</p>",
                    unsafe_allow_html=True,
                )
                google_email = st.text_input(
                    T["auth_google_input"],
                    value="artem.onisimov@student.tuke.sk",
                )
                g1, g2 = st.columns([1.5, 1])
                with g1:
                    if st.button(f"G  {T['auth_btn_google']}", use_container_width=True):
                        chosen_g = google_email.strip() or "artem.onisimov@student.tuke.sk"
                        st.session_state.user_account = {
                            "email": chosen_g,
                            "provider": "Google",
                        }
                        st.session_state.page = "main"
                        st.rerun()
                with g2:
                    if st.button(T["auth_btn_back"], use_container_width=True):
                        st.session_state.page = "main"
                        st.rerun()

    render_bottom_footer()
    st.stop()


# ==========================================
# STRÁNKA 2: HLAVNÁ APLIKÁCIA (DISPEČING AEROFLUX)
# ==========================================
render_top_navbar()
st.markdown("<div style='margin-bottom: 6px;'></div>", unsafe_allow_html=True)

# --- GLOBÁLNE FILTRE ---
ctrl_col1, ctrl_col2, ctrl_col3, ctrl_col4 = st.columns([1.4, 1.4, 1.6, 1.2])

with ctrl_col1:
    selected_city = st.selectbox(
        T["city"],
        ["Košice", "Bratislava", "Nitra", "Prešov"],
        key="city_select",
    )
with ctrl_col2:
    selected_day = st.selectbox(
        T["day"],
        ["Pondelok", "Utorok", "Streda", "Štvrtok", "Piatok"],
        format_func=lambda d: T["days_map"][d],
        key="day_select",
    )
with ctrl_col3:
    selected_zones = st.multiselect(
        T["zones"],
        ["Auto", "Pešia"],
        default=["Auto", "Pešia"],
        format_func=lambda z: T["zones_map"][z],
    )
with ctrl_col4:
    st.markdown('<div style="margin-top: 28px;"></div>', unsafe_allow_html=True)
    only_sla = st.checkbox(T["only_sla"], value=False)

display_day = T["days_map"][selected_day]

st.markdown("---")

tab1, tab2 = st.tabs([T["tab_dispatch"], T["tab_create"]])

# ==========================================
# TAB 2: VYTVORIŤ TRASU
# ==========================================
with tab2:
    st.subheader(T["add_pkg_header"].format(city=selected_city, day=display_day))
    st.markdown(T["geo_desc"].format(city=selected_city))

    geo_col1, geo_col2 = st.columns([3.5, 1.5])
    with geo_col1:
        express_address = st.text_input(
            "Address",
            placeholder=T["geo_placeholder"].format(city=selected_city),
            label_visibility="collapsed",
        )
    with geo_col2:
        if st.button(T["btn_add_express"], use_container_width=True):
            if express_address.strip():
                url = "https://nominatim.openstreetmap.org/search"
                params = {
                    "q": f"{express_address.strip()}, {selected_city}, Slovakia",
                    "format": "json",
                    "limit": 1,
                }
                headers = {"User-Agent": "AerofluxGlobalDelivery/15.6"}

                try:
                    with st.spinner(T["spinner_geo"].format(city=selected_city)):
                        resp = requests.get(url, params=params, headers=headers, timeout=8)
                        data = resp.json()

                    if data:
                        lat = float(data[0]["lat"])
                        lon = float(data[0]["lon"])
                        official_name = data[0]["display_name"].split(",")[0]
                        day_list = st.session_state.cities_data[selected_city][selected_day]
                        new_pkg_id = f"AF-{selected_city[:2].upper()}-EXP-{len(day_list) + 1}"

                        day_list.append(
                            {
                                "ID_balíka": new_pkg_id,
                                "Adresa": f"{official_name} (Expres)",
                                "Lat": lat,
                                "Lon": lon,
                                "Priorita_do_času": "EXPRES",
                                "Zóna": "Auto",
                                "Doručené": False,
                                "Zmazať": False,
                            }
                        )
                        st.success(
                            T["geo_success"].format(
                                name=official_name, day=display_day, city=selected_city
                            )
                        )
                    else:
                        st.error(T["geo_not_found"])
                except Exception:
                    st.error(T["geo_err"])
            else:
                st.warning(T["geo_warn"])

    st.markdown("---")
    st.markdown(f"#### {T['csv_header']}")
    uploaded_file = st.file_uploader(T["csv_upload"], type=["csv"])


# ==========================================
# TAB 1: DISPEČING A PREHĽAD
# ==========================================
with tab1:
    if uploaded_file is not None:
        raw_df = pd.read_csv(uploaded_file)
        df_packages = build_packages_dataframe(
            raw_df.to_dict(orient="records") if not raw_df.empty else []
        )
    else:
        df_packages = build_packages_dataframe(
            st.session_state.cities_data[selected_city][selected_day]
        )

    if not df_packages.empty:
        if selected_zones:
            df_packages = df_packages[df_packages["Zóna"].isin(selected_zones)]
        else:
            df_packages = df_packages.iloc[0:0].copy()

        if only_sla and not df_packages.empty:
            df_packages = df_packages[
                df_packages["Priorita_do_času"].astype(str).str.strip() != ""
            ]

    if not df_packages.empty:
        df_undelivered = df_packages[df_packages["Doručené"] == False].copy()
        df_delivered = df_packages[df_packages["Doručené"] == True].copy()
    else:
        df_undelivered = pd.DataFrame(columns=PACKAGE_COLUMNS)
        df_delivered = pd.DataFrame(columns=PACKAGE_COLUMNS)

    depot_coords = DEPOTS[selected_city]
    route_coords = [depot_coords]
    final_order = []

    if not df_undelivered.empty:
        original_coords = [depot_coords] + [
            [float(row["Lat"]), float(row["Lon"])]
            for _, row in df_undelivered.iterrows()
        ]
        original_dist, _, _ = get_route_data(original_coords)

        current_loc = depot_coords
        priority_df = df_undelivered[
            df_undelivered["Priorita_do_času"].astype(str).str.strip() != ""
        ]
        current_loc = process_group(priority_df, current_loc, final_order, route_coords)

        pesia_df = df_undelivered[
            (df_undelivered["Priorita_do_času"].astype(str).str.strip() == "")
            & (df_undelivered["Zóna"] == "Pešia")
        ]
        current_loc = process_group(pesia_df, current_loc, final_order, route_coords)

        auto_df = df_undelivered[
            (df_undelivered["Priorita_do_času"].astype(str).str.strip() == "")
            & (df_undelivered["Zóna"] == "Auto")
        ]
        process_group(auto_df, current_loc, final_order, route_coords)

        order_map = {pkg_id: idx + 1 for idx, pkg_id in enumerate(final_order)}
        df_undelivered["Poradie_doručenia"] = (
            df_undelivered["ID_balíka"].map(order_map).fillna(0).astype(int)
        )
    else:
        original_dist = 0.0

    if not df_delivered.empty:
        df_delivered["Poradie_doručenia"] = 0

    if not df_undelivered.empty or not df_delivered.empty:
        df_combined = pd.concat([df_undelivered, df_delivered], ignore_index=True)
        df_combined = df_combined.sort_values(
            by=["Doručené", "Poradie_doručenia"]
        ).reset_index(drop=True)
    else:
        df_combined = pd.DataFrame(columns=["Poradie_doručenia"] + PACKAGE_COLUMNS)

    optimized_dist, optimized_dur, osrm_geometry = get_route_data(route_coords)
    saved_distance = optimized_dist - original_dist if not df_undelivered.empty else 0.0
    gmaps_url = build_google_maps_url(route_coords)

    # Metriky
    st.subheader(T["route_overview"].format(city=selected_city, day=display_day))
    met_col1, met_col2, met_col3, met_col4, met_col5 = st.columns(5)

    remaining_sla_count = (
        len(
            df_undelivered[
                df_undelivered["Priorita_do_času"].astype(str).str.strip() != ""
            ]
        )
        if not df_undelivered.empty
        else 0
    )

    met_col1.metric(T["met_remaining"], len(df_undelivered))
    met_col2.metric(T["met_sla"], remaining_sla_count)
    met_col3.metric(T["met_delivered"], len(df_delivered))
    met_col4.metric(
        T["met_km"],
        f"{optimized_dist:.1f} km",
        delta=f"{saved_distance:.1f} km" if not df_undelivered.empty else None,
        delta_color="inverse",
    )
    met_col5.metric(T["met_time"], f"{optimized_dur:.0f} {T['min_unit']}")

    st.markdown("---")
    st.subheader(T["schedule_header"])

    if not df_combined.empty:
        df_view = df_combined.copy()
        df_view["Zóna_display"] = df_view["Zóna"].map(lambda z: T["zones_map"].get(z, z))

        display_cols = [
            "Doručené",
            "Zmazať",
            "Poradie_doručenia",
            "ID_balíka",
            "Adresa",
            "Priorita_do_času",
            "Zóna_display",
        ]

        def highlight_row(row):
            if bool(row["Doručené"]):
                return [
                    "background-color: #0A1424; color: #64748B; text-decoration: line-through;"
                    for _ in row
                ]
            if str(row["Priorita_do_času"]).strip() != "":
                return ["background-color: #8B0000; color: #FFFFFF;" for _ in row]
            return ["" for _ in row]

        styled_df = df_view[display_cols].style.apply(highlight_row, axis=1)
        editor_key = (
            f"aeroflux_editor_{selected_city}_{selected_day}_{st.session_state.lang}_{len(df_view)}"
        )

        edited_df = st.data_editor(
            styled_df,
            key=editor_key,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Doručené": st.column_config.CheckboxColumn(T["col_delivered"]),
                "Zmazať": st.column_config.CheckboxColumn(T["col_delete"]),
                "Poradie_doručenia": st.column_config.NumberColumn(
                    T["col_order"], format="%d", disabled=True
                ),
                "ID_balíka": st.column_config.TextColumn(T["col_id"], disabled=True),
                "Adresa": st.column_config.TextColumn(T["col_addr"], disabled=True),
                "Priorita_do_času": st.column_config.TextColumn(T["col_sla"], disabled=True),
                "Zóna_display": st.column_config.TextColumn(T["col_zone"], disabled=True),
            },
        )

        if uploaded_file is None:
            edited_dict = edited_df.set_index("ID_balíka").to_dict("index")
            new_day_data = []
            changes_made = False

            for pkg in st.session_state.cities_data[selected_city][selected_day]:
                pkg_id = pkg["ID_balíka"]
                if pkg_id in edited_dict:
                    if bool(edited_dict[pkg_id].get("Zmazať", False)):
                        changes_made = True
                        continue
                    new_delivered = bool(edited_dict[pkg_id].get("Doručené", False))
                    if bool(pkg.get("Doručené", False)) != new_delivered:
                        pkg["Doručené"] = new_delivered
                        changes_made = True
                new_day_data.append(pkg)

            if changes_made:
                st.session_state.cities_data[selected_city][selected_day] = new_day_data
                st.rerun()

        act_col1, act_col2 = st.columns([1.4, 1.6])
        with act_col1:
            export_cols = [
                "Poradie_doručenia",
                "ID_balíka",
                "Adresa",
                "Priorita_do_času",
                "Zóna",
                "Doručené",
            ]
            csv_data = df_combined[export_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                label=T["btn_csv"],
                data=csv_data,
                file_name=f"aeroflux_harmonogram_{selected_city}_{selected_day}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with act_col2:
            st.link_button(
                T["btn_gmaps"],
                url=gmaps_url,
                use_container_width=True,
            )
    else:
        st.info(T["empty_info"].format(city=selected_city, day=display_day))

    # Generovanie mapy v štýle Google Maps (v neónovo modrom rámiku)
    st.markdown("---")
    st.subheader(T["map_header"].format(city=selected_city))

    _, map_col, _ = st.columns([0.08, 0.84, 0.08])
    with map_col:
        m = folium.Map(
            location=MAP_CENTERS[selected_city],
            zoom_start=13,
            tiles=None,
        )

        folium.TileLayer(
            tiles="https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}",
            attr="Google Maps",
            name="Google Maps",
            overlay=False,
            control=True,
            show=True,
        ).add_to(m)

        folium.TileLayer(
            tiles="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}",
            attr="Google Hybrid",
            name="Google Satellite",
            overlay=False,
            control=True,
            show=False,
        ).add_to(m)

        folium.LayerControl(position="topright", collapsed=True).add_to(m)

        folium.Marker(
            location=depot_coords,
            popup=f"<b>{T['depot_label']}</b><br>{selected_city}",
            tooltip=f"{T['depot_label']} - {selected_city}",
            icon=folium.Icon(color="orange", icon="flag"),
        ).add_to(m)

        if not df_combined.empty:
            for _, row in df_combined.iterrows():
                is_delivered = bool(row["Doručené"])
                has_sla = str(row["Priorita_do_času"]).strip() != ""
                zone_localized = T["zones_map"].get(row["Zóna"], row["Zóna"])

                if is_delivered:
                    marker_color = "lightgray"
                    marker_icon = "ok"
                elif has_sla:
                    marker_color = "darkred"
                    marker_icon = (
                        "flash"
                        if str(row["Priorita_do_času"]).strip() == "EXPRES"
                        else "info-sign"
                    )
                elif row["Zóna"] == "Pešia":
                    marker_color = "green"
                    marker_icon = "user"
                else:
                    marker_color = "blue"
                    marker_icon = "home"

                if is_delivered:
                    popup_html = f"<b>[{T['delivered_badge']}]</b><br>{row['ID_balíka']}<br>{row['Adresa']}"
                    tooltip_txt = f"{T['delivered_badge']}: {row['ID_balíka']}"
                else:
                    order_num = int(row["Poradie_doručenia"])
                    popup_html = (
                        f"<b>{T['stop_label']} {order_num}</b><br>{row['ID_balíka']}<br>"
                        f"{row['Adresa']}<br>{T['col_zone']}: {zone_localized}"
                    )
                    if has_sla:
                        popup_html += f"<br><b>SLA: {row['Priorita_do_času']}</b>"
                    tooltip_txt = f"{order_num}. {row['ID_balíka']}"

                folium.Marker(
                    location=[float(row["Lat"]), float(row["Lon"])],
                    popup=popup_html,
                    tooltip=tooltip_txt,
                    icon=folium.Icon(color=marker_color, icon=marker_icon),
                ).add_to(m)

            if not df_undelivered.empty and len(osrm_geometry) > 1:
                folium.PolyLine(
                    locations=osrm_geometry,
                    color="#0A1424",
                    weight=7,
                    opacity=0.45,
                ).add_to(m)
                folium.PolyLine(
                    locations=osrm_geometry,
                    color="#FF7A00",
                    weight=5,
                    opacity=0.95,
                    tooltip=T["route_tooltip"],
                ).add_to(m)

        st_folium(m, use_container_width=True, height=440, returned_objects=[])

render_bottom_footer()
