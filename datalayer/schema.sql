-- Tables of the plant database (TimescaleDB = PostgreSQL + time-series tables called hypertables).

-- live values: one row per value change, the way a historian stores tags
CREATE TABLE tag_values (
    time       timestamptz NOT NULL,
    equipment  text        NOT NULL,      -- IMM-01, HU-01, ...
    tag        text        NOT NULL,      -- Process/MoldTemperature, ...
    value      double precision,          -- numbers
    text_value text                       -- everything that is not a number (phase names, ...)
);
SELECT create_hypertable('tag_values', 'time');
CREATE INDEX ON tag_values (equipment, tag, time DESC);

-- events: one row per thing that happened
CREATE TABLE shots (
    time              timestamptz NOT NULL,
    machine_id        text NOT NULL,
    shot_no           integer NOT NULL,
    mold_temp_c       double precision,
    melt_temp_c       double precision,
    inj_pressure_mpa  double precision,
    hold_pressure_mpa double precision,
    hold_time_s       double precision,
    cooling_time_s    double precision,
    cycle_time_s      double precision
);
SELECT create_hypertable('shots', 'time');

CREATE TABLE inspections (
    time        timestamptz NOT NULL,
    station_id  text NOT NULL,
    inspect_no  integer NOT NULL,
    machine_id  text,                     -- read from the mark molded into the part
    result      text NOT NULL,            -- pass / fail
    defect_type text NOT NULL             -- none, flow_mark, sink_mark, short_shot
);
SELECT create_hypertable('inspections', 'time');

CREATE TABLE paint_panels (
    time               timestamptz NOT NULL,
    booth_id           text NOT NULL,
    panel_no           integer NOT NULL,
    booth_temp_c       double precision,
    booth_humidity_pct double precision,
    viscosity_s        double precision,
    film_thickness_um  double precision,
    result             text NOT NULL,
    defect_type        text NOT NULL
);
SELECT create_hypertable('paint_panels', 'time');

CREATE TABLE alarms (
    time       timestamptz NOT NULL,
    equipment  text NOT NULL,
    alarm      text NOT NULL,             -- VibrationHigh, MoldTemperatureLow, ...
    state      text NOT NULL,             -- Normal / Warning / Alarm: the state the alarm entered
    severity   integer NOT NULL,
    value      double precision,
    alarm_limit double precision,
    message    text
);
SELECT create_hypertable('alarms', 'time');
