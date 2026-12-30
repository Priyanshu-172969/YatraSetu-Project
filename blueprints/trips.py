"""
blueprints/trips.py - Owner-Scoped Private Trip Planner Routes
Guests visiting /trips see an informative public overview with Sign In / Sign Up CTAs.
Every create/view/edit/delete/stop route requires authentication AND enforces strict user_id ownership.
"""

import math
from flask import abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException
from db import DatabaseConnectionError, escape_like
from services.auth_helpers import catalog_login_required, get_current_user, user_login_required
from services.db_proxy import execute_query, fetch_all, fetch_one, get_db_cursor


@catalog_login_required
def trip_list():
    try:
        user = get_current_user()
        city_rows = fetch_all("SELECT DISTINCT starting_city FROM budget_estimates ORDER BY starting_city ASC")
        starting_cities = [r['starting_city'] for r in city_rows if isinstance(r, dict) and 'starting_city' in r]

        if not user:
            return render_template('trips/guest.html', starting_cities=starting_cities)

        search_query = (request.args.get('q') or '').strip()[:120]
        selected_origin = (request.args.get('origin') or '').strip()[:100]
        try:
            page = max(1, int(request.args.get('page', 1)))
        except (ValueError, TypeError):
            page = 1
        per_page = 12

        where_clauses = ["t.user_id = %s"]
        params = [user['user_id']]
        if search_query:
            where_clauses.append("t.trip_name LIKE %s ESCAPE '\\\\'")
            params.append(f"%{escape_like(search_query)}%")
        if selected_origin:
            where_clauses.append("t.starting_city = %s")
            params.append(selected_origin)
        where_sql = "WHERE " + " AND ".join(where_clauses)

        count_row = fetch_one(f"SELECT COUNT(*) AS c FROM trip_plans t {where_sql}", params)
        total_matches = int(count_row['c']) if isinstance(count_row, dict) and 'c' in count_row else 0
        total_pages = max(1, math.ceil(total_matches / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        trips = fetch_all(f"""
            SELECT t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes,
                   t.created_at, t.updated_at, COUNT(s.stop_id) AS total_stops,
                   COALESCE(SUM(s.planned_days), 0) AS total_allocated_days
            FROM trip_plans t
            LEFT JOIN trip_plan_destinations s ON t.trip_id = s.trip_id
            {where_sql}
            GROUP BY t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes, t.created_at, t.updated_at
            ORDER BY t.updated_at DESC, t.trip_id DESC
            LIMIT %s OFFSET %s
        """, params + [per_page, offset])

        origin_rows = fetch_all(
            "SELECT DISTINCT starting_city FROM trip_plans WHERE user_id = %s ORDER BY starting_city ASC",
            (user['user_id'],),
        )
        origins = [r['starting_city'] for r in origin_rows if isinstance(r, dict) and 'starting_city' in r]
        for city in starting_cities:
            if city not in origins:
                origins.append(city)
        origins.sort()

        form_values = session.pop('trip_create_draft', None) or {}
        return render_template(
            'trips/list.html',
            trips=trips,
            starting_cities=starting_cities,
            origins=origins,
            search_query=search_query,
            selected_origin=selected_origin,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
            form_values=form_values,
        )
    except DatabaseConnectionError:
        current_app.logger.error("Trip list DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@user_login_required
def trip_create():
    user = get_current_user()
    try:
        trip_name = request.form.get('trip_name', '').strip()
        starting_city = request.form.get('starting_city', '').strip()
        planned_duration_raw = request.form.get('planned_duration_days', '1').strip()
        notes = request.form.get('notes', '').strip()
        draft = {
            'trip_name': trip_name[:150],
            'starting_city': starting_city[:100],
            'planned_duration_days': planned_duration_raw[:16],
            'notes': notes[:2000],
        }

        if not trip_name or not starting_city:
            session['trip_create_draft'] = draft
            flash("Trip name and starting city are required.", "error")
            return redirect(url_for('trip_list'))

        if len(trip_name) > 150 or len(starting_city) > 100:
            session['trip_create_draft'] = draft
            flash("Trip name or starting city exceeds the maximum allowed length.", "error")
            return redirect(url_for('trip_list'))

        max_notes = int(current_app.config.get('MAX_TRIP_NOTES_LENGTH', 2000))
        if len(notes) > max_notes:
            session['trip_create_draft'] = draft
            flash(f"Trip notes must be {max_notes} characters or fewer.", "error")
            return redirect(url_for('trip_list'))

        try:
            days = int(planned_duration_raw)
            if days < 1 or days > 90:
                session['trip_create_draft'] = draft
                flash("Planned trip duration must be between 1 and 90 days.", "error")
                return redirect(url_for('trip_list'))
        except (ValueError, TypeError):
            session['trip_create_draft'] = draft
            flash("Planned duration must be a valid number of days (1-90).", "error")
            return redirect(url_for('trip_list'))

        max_trips = int(current_app.config.get('MAX_TRIPS_PER_USER', 50))
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT user_id FROM users WHERE user_id = %s FOR UPDATE", (user['user_id'],))
            cursor.fetchone()
            cursor.execute("SELECT COUNT(*) AS c FROM trip_plans WHERE user_id = %s", (user['user_id'],))
            cur_count = int(cursor.fetchone()['c'])
            if cur_count >= max_trips:
                flash(f"You have reached the maximum of {max_trips} itineraries per account.", "warning")
                return redirect(url_for('trip_list'))
            cursor.execute("""
                INSERT INTO trip_plans (user_id, trip_name, starting_city, planned_duration_days, notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (user['user_id'], trip_name, starting_city, days, notes if notes else None))
            trip_id = cursor.lastrowid

        flash(f"Trip plan '{trip_name}' created successfully!", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip create DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error creating trip plan for user_id=%s: %s", user['user_id'], type(e).__name__)
        flash("An unexpected error occurred while creating the trip plan. Please try again.", "error")
        return redirect(url_for('trip_list'))


@user_login_required
def trip_detail(trip_id):
    user = get_current_user()
    try:
        trip = fetch_one(
            "SELECT * FROM trip_plans WHERE trip_id = %s AND user_id = %s",
            (trip_id, user['user_id'])
        )
        if not trip:
            abort(404)

        stops = fetch_all("""
            SELECT s.stop_id, s.trip_id, s.destination_id, s.visit_order, s.planned_days, s.stop_notes,
                   c.place_name, c.locality_city, c.state_ut, c.category
            FROM trip_plan_destinations s
            INNER JOIN destination_core c ON s.destination_id = c.destination_id
            INNER JOIN trip_plans t ON s.trip_id = t.trip_id
            WHERE s.trip_id = %s AND t.user_id = %s
            ORDER BY s.visit_order ASC
        """, (trip_id, user['user_id']))

        all_destinations = fetch_all("SELECT serial_no, destination_id, place_name, state_ut FROM destination_core WHERE is_active = 1 ORDER BY serial_no ASC, destination_id ASC")
        stop_draft = session.pop(f'stop_draft_{trip_id}', None) or {}
        return render_template('trips/detail.html', trip=trip, stops=stops, all_destinations=all_destinations, stop_form=stop_draft)
    except DatabaseConnectionError:
        current_app.logger.error("Trip detail DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@user_login_required
def trip_edit(trip_id):
    user = get_current_user()
    try:
        trip = fetch_one(
            "SELECT * FROM trip_plans WHERE trip_id = %s AND user_id = %s",
            (trip_id, user['user_id'])
        )
        if not trip:
            abort(404)

        if request.method == 'POST':
            trip_name = request.form.get('trip_name', '').strip()
            starting_city = request.form.get('starting_city', '').strip()
            planned_duration_raw = request.form.get('planned_duration_days', '1').strip()
            notes = request.form.get('notes', '').strip()
            edit_draft = {
                'trip_name': trip_name[:150],
                'starting_city': starting_city[:100],
                'planned_duration_days': planned_duration_raw[:16],
                'notes': notes[:2000],
            }

            if not trip_name or not starting_city:
                session[f'trip_edit_draft_{trip_id}'] = edit_draft
                flash("Trip name and starting city are required.", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            if len(trip_name) > 150 or len(starting_city) > 100:
                session[f'trip_edit_draft_{trip_id}'] = edit_draft
                flash("Trip name or starting city exceeds the maximum allowed length.", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            max_notes = int(current_app.config.get('MAX_TRIP_NOTES_LENGTH', 2000))
            if len(notes) > max_notes:
                session[f'trip_edit_draft_{trip_id}'] = edit_draft
                flash(f"Trip notes must be {max_notes} characters or fewer.", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            try:
                days = int(planned_duration_raw)
                if days < 1 or days > 90:
                    session[f'trip_edit_draft_{trip_id}'] = edit_draft
                    flash("Planned trip duration must be between 1 and 90 days.", "error")
                    return redirect(url_for('trip_edit', trip_id=trip_id))
            except (ValueError, TypeError):
                session[f'trip_edit_draft_{trip_id}'] = edit_draft
                flash("Planned duration must be a valid number of days (1-90).", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            execute_query("""
                UPDATE trip_plans
                SET trip_name = %s, starting_city = %s, planned_duration_days = %s, notes = %s
                WHERE trip_id = %s AND user_id = %s
            """, (trip_name, starting_city, days, notes if notes else None, trip_id, user['user_id']))

            session.pop(f'trip_edit_draft_{trip_id}', None)
            flash("Trip plan details updated.", "success")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        edit_draft = session.pop(f'trip_edit_draft_{trip_id}', None)
        if edit_draft:
            trip = dict(trip)
            trip.update(edit_draft)
        city_rows = fetch_all("SELECT DISTINCT starting_city FROM budget_estimates ORDER BY starting_city ASC")
        starting_cities = [r['starting_city'] for r in city_rows if isinstance(r, dict) and 'starting_city' in r]
        return render_template('trips/edit.html', trip=trip, starting_cities=starting_cities)
    except DatabaseConnectionError:
        current_app.logger.error("Trip edit DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error updating trip %s for user_id=%s: %s", trip_id, user['user_id'], type(e).__name__)
        flash("An unexpected error occurred while updating the trip plan.", "error")
        return redirect(url_for('trip_edit', trip_id=trip_id))


@user_login_required
def trip_delete(trip_id):
    user = get_current_user()
    try:
        trip = fetch_one(
            "SELECT trip_name FROM trip_plans WHERE trip_id = %s AND user_id = %s",
            (trip_id, user['user_id'])
        )
        if not trip:
            abort(404)
        execute_query("DELETE FROM trip_plans WHERE trip_id = %s AND user_id = %s", (trip_id, user['user_id']))
        flash(f"Trip plan '{trip['trip_name']}' was successfully deleted.", "success")
        return redirect(url_for('trip_list'))
    except DatabaseConnectionError:
        current_app.logger.error("Trip delete DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error deleting trip %s for user_id=%s: %s", trip_id, user['user_id'], type(e).__name__)
        flash("An error occurred while deleting the trip plan.", "error")
        return redirect(url_for('trip_list'))


@user_login_required
def trip_add_stop(trip_id):
    user = get_current_user()
    try:
        trip = fetch_one(
            "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s",
            (trip_id, user['user_id'])
        )
        if not trip:
            abort(404)

        dest_id_raw = request.form.get('destination_id', '').strip()
        planned_days_raw = request.form.get('planned_days', '1').strip()
        stop_notes = request.form.get('stop_notes', '').strip()
        stop_draft = {
            'destination_id': dest_id_raw[:20],
            'planned_days': planned_days_raw[:16],
            'stop_notes': stop_notes[:1000],
        }

        max_stop_notes = int(current_app.config.get('MAX_STOP_NOTES_LENGTH', 1000))
        if len(stop_notes) > max_stop_notes:
            session[f'stop_draft_{trip_id}'] = stop_draft
            flash(f"Stop notes must be {max_stop_notes} characters or fewer.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        try:
            dest_id = int(dest_id_raw)
            dest = fetch_one("SELECT destination_id FROM destination_core WHERE destination_id = %s AND is_active = 1", (dest_id,))
            if not dest:
                session[f'stop_draft_{trip_id}'] = stop_draft
                flash("Selected destination does not exist.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            session[f'stop_draft_{trip_id}'] = stop_draft
            flash("Invalid destination selected.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                session[f'stop_draft_{trip_id}'] = stop_draft
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            session[f'stop_draft_{trip_id}'] = stop_draft
            flash("Planned stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        max_stops = int(current_app.config.get('MAX_STOPS_PER_TRIP', 40))
        is_duplicate = False
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s FOR UPDATE",
                (trip_id, user['user_id'])
            )
            if not cursor.fetchone():
                abort(404)
            cursor.execute("SELECT COUNT(*) AS c FROM trip_plan_destinations WHERE trip_id = %s", (trip_id,))
            if int(cursor.fetchone()['c']) >= max_stops:
                flash(f"This itinerary has reached the maximum of {max_stops} stops.", "warning")
                return redirect(url_for('trip_detail', trip_id=trip_id))
            cursor.execute(
                "SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s AND destination_id = %s LIMIT 1",
                (trip_id, dest_id),
            )
            is_duplicate = bool(cursor.fetchone())
            cursor.execute(
                "SELECT COALESCE(MAX(visit_order), 0) + 1 AS next_order "
                "FROM trip_plan_destinations WHERE trip_id = %s",
                (trip_id,)
            )
            next_order = cursor.fetchone()['next_order']
            cursor.execute("""
                INSERT INTO trip_plan_destinations (trip_id, destination_id, visit_order, planned_days, stop_notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (trip_id, dest_id, next_order, planned_days, stop_notes if stop_notes else None))

        if is_duplicate:
            flash("Stop added. Note: this destination already appeared earlier in your itinerary.", "warning")
        else:
            flash("Destination stop added to itinerary.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip add_stop DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error adding stop to trip %s: %s", trip_id, type(e).__name__)
        flash("An error occurred while adding the destination stop.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@user_login_required
def trip_update_stop(trip_id, stop_id):
    user = get_current_user()
    try:
        trip = fetch_one(
            "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s",
            (trip_id, user['user_id'])
        )
        if not trip:
            abort(404)

        stop = fetch_one(
            "SELECT stop_id, visit_order FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s",
            (stop_id, trip_id)
        )
        if not stop:
            flash("Stop record not found.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        planned_days_raw = request.form.get('planned_days', '1').strip()
        stop_notes = request.form.get('stop_notes', '').strip()

        max_stop_notes = int(current_app.config.get('MAX_STOP_NOTES_LENGTH', 1000))
        if len(stop_notes) > max_stop_notes:
            flash(f"Stop notes must be {max_stop_notes} characters or fewer.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            flash("Planned stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        execute_query("""
            UPDATE trip_plan_destinations
            SET planned_days = %s, stop_notes = %s
            WHERE stop_id = %s AND trip_id = %s
        """, (planned_days, stop_notes if stop_notes else None, stop_id, trip_id))

        flash(f"Stop #{stop['visit_order']} details updated successfully.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip update_stop DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error updating stop %s in trip %s: %s", stop_id, trip_id, type(e).__name__)
        flash("An error occurred while updating the stop details.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@user_login_required
def trip_add_stop_from_dest(destination_id):
    user = get_current_user()
    try:
        dest = fetch_one("SELECT destination_id FROM destination_core WHERE destination_id = %s AND is_active = 1", (destination_id,))
        if not dest:
            abort(404)

        trip_id_raw = request.form.get('trip_id', '').strip()
        planned_days_raw = request.form.get('planned_days', '1').strip()

        try:
            trip_id = int(trip_id_raw)
            trip = fetch_one(
                "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s",
                (trip_id, user['user_id'])
            )
            if not trip:
                flash("Selected trip plan was not found in your account.", "error")
                return redirect(url_for('destination_detail', destination_id=destination_id))
        except (ValueError, TypeError):
            flash("Invalid trip plan selected.", "error")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('destination_detail', destination_id=destination_id))
        except (ValueError, TypeError):
            flash("Stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        max_stops = int(current_app.config.get('MAX_STOPS_PER_TRIP', 40))
        is_duplicate = False
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s FOR UPDATE",
                (trip_id, user['user_id'])
            )
            if not cursor.fetchone():
                abort(404)
            cursor.execute("SELECT COUNT(*) AS c FROM trip_plan_destinations WHERE trip_id = %s", (trip_id,))
            if int(cursor.fetchone()['c']) >= max_stops:
                flash(f"This itinerary has reached the maximum of {max_stops} stops.", "warning")
                return redirect(url_for('trip_detail', trip_id=trip_id))
            cursor.execute(
                "SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s AND destination_id = %s LIMIT 1",
                (trip_id, destination_id),
            )
            is_duplicate = bool(cursor.fetchone())
            cursor.execute(
                "SELECT COALESCE(MAX(visit_order), 0) + 1 AS next_order "
                "FROM trip_plan_destinations WHERE trip_id = %s",
                (trip_id,)
            )
            next_order = cursor.fetchone()['next_order']
            cursor.execute("""
                INSERT INTO trip_plan_destinations (trip_id, destination_id, visit_order, planned_days, stop_notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (trip_id, destination_id, next_order, planned_days, None))

        if is_duplicate:
            flash("Destination added. Note: it already appeared earlier in this itinerary.", "warning")
        else:
            flash("Destination added to your selected itinerary!", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip add_stop_from_dest DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error adding stop from destination %s: %s", destination_id, type(e).__name__)
        flash("An error occurred while adding destination to the trip plan.", "error")
        return redirect(url_for('destination_detail', destination_id=destination_id))


@user_login_required
def trip_delete_stop(trip_id, stop_id):
    user = get_current_user()
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s FOR UPDATE",
                (trip_id, user['user_id'])
            )
            if not cursor.fetchone():
                abort(404)
            cursor.execute("DELETE FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s", (stop_id, trip_id))
            cursor.execute(
                "SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s ORDER BY visit_order ASC",
                (trip_id,)
            )
            remaining = cursor.fetchall()
            for idx, r in enumerate(remaining, start=1):
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (-idx, r['stop_id']))
            for idx, r in enumerate(remaining, start=1):
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (idx, r['stop_id']))

        flash("Stop removed and sequence re-numbered.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip delete_stop DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error removing stop %s from trip %s: %s", stop_id, trip_id, type(e).__name__)
        flash("An error occurred while removing the stop.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@user_login_required
def trip_move_stop(trip_id, stop_id, direction):
    user = get_current_user()
    try:
        if direction not in ('up', 'down'):
            flash("Invalid stop movement direction.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT trip_id FROM trip_plans WHERE trip_id = %s AND user_id = %s FOR UPDATE",
                (trip_id, user['user_id'])
            )
            if not cursor.fetchone():
                abort(404)
            cursor.execute(
                "SELECT visit_order FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s",
                (stop_id, trip_id)
            )
            current = cursor.fetchone()
            if not current:
                flash("Stop record not found.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))

            curr_order = current['visit_order']
            target_order = curr_order - 1 if direction == 'up' else curr_order + 1
            cursor.execute(
                "SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s AND visit_order = %s",
                (trip_id, target_order)
            )
            adjacent = cursor.fetchone()
            if adjacent:
                adj_id = adjacent['stop_id']
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = 0 WHERE stop_id = %s", (stop_id,))
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (curr_order, adj_id))
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (target_order, stop_id))

        flash("Stop order updated.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))
    except DatabaseConnectionError:
        current_app.logger.error("Trip move_stop DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error moving stop %s in trip %s: %s", stop_id, trip_id, type(e).__name__)
        flash("An error occurred while updating stop order.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))
