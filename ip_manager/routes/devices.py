from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..authz import admin_required, login_required
from ..services.devices import (
    PER_PAGE_OPTIONS,
    create_device,
    delete_device,
    delete_devices,
    device_from_form,
    paginate_devices,
    update_device,
)
from ..services.ip_resources import available_for_subnet, subnet_summary
from ..services.device_types import active_device_type_names
from ..services.rules import SUBNETS
from ..db import get_db


bp = Blueprint("devices", __name__)

SEARCH_FILTER_KEYS = ("ip", "computer_name", "user_name", "os", "department", "floor", "device_type", "model")
SORT_KEYS = ("sort", "direction")


def device_filters(source=None):
    source = source or request.args
    return {key: source.get(key, "").strip() for key in (*SEARCH_FILTER_KEYS, *SORT_KEYS)}


def positive_int(value, default=1):
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return default


def pagination_links(current_page, total_pages):
    candidates = {1, total_pages}
    candidates.update(range(max(1, current_page - 2), min(total_pages, current_page + 2) + 1))
    pages = sorted(candidates)
    links = []
    previous = None
    for page in pages:
        if previous is not None and page - previous > 1:
            links.append(None)
        links.append(page)
        previous = page
    return links


@bp.route("/devices")
@login_required
def list_devices():
    filters = device_filters()
    requested_per_page = positive_int(request.args.get("per_page"), PER_PAGE_OPTIONS[0])
    per_page = requested_per_page if requested_per_page in PER_PAGE_OPTIONS else PER_PAGE_OPTIONS[0]
    requested_page = positive_int(request.args.get("page"), 1)
    devices, pagination = paginate_devices(filters, page=requested_page, per_page=per_page)
    search_args = {key: filters[key] for key in SEARCH_FILTER_KEYS}
    list_args = {
        **search_args,
        "sort": filters["sort"],
        "direction": filters["direction"],
        "per_page": per_page,
    }
    sortable_fields = ("ip", "computer_name", "user_name", "os", "department", "floor", "device_type", "model")
    sort_urls = {}
    for sort_key in sortable_fields:
        next_direction = "desc" if filters["sort"] == sort_key and filters["direction"] != "desc" else "asc"
        sort_urls[sort_key] = url_for(
            "devices.list_devices",
            **search_args,
            sort=sort_key,
            direction=next_direction,
            per_page=per_page,
            page=1,
        )

    pagination["links"] = [
        None
        if page_number is None
        else {
            "number": page_number,
            "url": url_for("devices.list_devices", **list_args, page=page_number),
        }
        for page_number in pagination_links(pagination["page"], pagination["total_pages"])
    ]
    pagination["previous_url"] = (
        url_for("devices.list_devices", **list_args, page=pagination["previous_page"])
        if pagination["has_previous"]
        else None
    )
    pagination["next_url"] = (
        url_for("devices.list_devices", **list_args, page=pagination["next_page"])
        if pagination["has_next"]
        else None
    )
    return render_template(
        "devices/list.html",
        devices=devices,
        filters=filters,
        search_args=search_args,
        list_args=list_args,
        sort_urls=sort_urls,
        pagination=pagination,
        per_page_options=PER_PAGE_OPTIONS,
        device_types=active_device_type_names(),
    )


@bp.route("/devices/new", methods=("GET", "POST"))
@admin_required
def new_device():
    selected_ip = request.args.get("ip", "").strip() if request.method == "GET" else request.form.get("ip", "").strip()
    device_types = active_device_type_names()
    data = device_from_form(request.form) if request.method == "POST" else {"ip": selected_ip, "computer_name": "", "user_name": "", "os": "", "department": "", "floor": "", "device_type": device_types[0] if device_types else "", "model": "", "note": ""}
    errors = []
    if request.method == "POST":
        _, errors = create_device(data)
        if not errors:
            flash("設備已新增。", "success")
            return redirect(url_for("devices.list_devices"))
    return render_template("devices/form.html", title="新增設備", data=data, errors=errors, device_types=device_types, submit_label="新增設備")


@bp.route("/devices/<int:device_id>/edit", methods=("GET", "POST"))
@admin_required
def edit_device(device_id):
    existing = get_db().execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if existing is None:
        return render_template("error.html", code=404, title="找不到設備", message="這筆設備資料不存在。"), 404
    data = device_from_form(request.form) if request.method == "POST" else dict(existing)
    errors = []
    if request.method == "POST":
        _, errors = update_device(device_id, data)
        if not errors:
            flash("設備資料已更新。", "success")
            return redirect(url_for("devices.list_devices"))
    device_types = active_device_type_names()
    if data.get("device_type") and data["device_type"] not in device_types:
        device_types = [data["device_type"]] + device_types
    return render_template("devices/form.html", title="編輯設備", data=data, errors=errors, device_types=device_types, submit_label="儲存變更")


@bp.route("/devices/<int:device_id>/delete", methods=("POST",))
@admin_required
def remove_device(device_id):
    ok, message = delete_device(device_id)
    flash(message, "success" if ok else "error")
    return redirect(url_for("devices.list_devices"))


@bp.route("/devices/bulk-delete", methods=("POST",))
@admin_required
def bulk_remove_devices():
    deleted_count, message = delete_devices(request.form.getlist("device_ids"))
    flash(message, "success" if deleted_count else "error")

    filters = device_filters(request.form)
    per_page = positive_int(request.form.get("per_page"), PER_PAGE_OPTIONS[0])
    if per_page not in PER_PAGE_OPTIONS:
        per_page = PER_PAGE_OPTIONS[0]
    return_args = {
        **{key: filters[key] for key in SEARCH_FILTER_KEYS},
        "sort": filters["sort"],
        "direction": filters["direction"],
        "per_page": per_page,
        "page": positive_int(request.form.get("page"), 1),
    }
    return redirect(url_for("devices.list_devices", **return_args))


@bp.route("/ip-resources")
@login_required
def ip_resources():
    subnet_text = request.args.get("subnet", str(SUBNETS[-1]))
    selected = next((summary for summary in subnet_summary() if summary["network"] == subnet_text), None)
    if selected is None:
        selected = subnet_summary()[-1]
    return render_template("devices/ip_resources.html", summaries=subnet_summary(), selected=selected)
