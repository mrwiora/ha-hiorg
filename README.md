# HiOrg Calendar Integration for Home Assistant

A custom Home Assistant integration that fetches calendar entries from HiOrg-Server and makes them available as calendar entities in Home Assistant.

## Features

- 📅 Fetch calendar entries from HiOrg-Server REST API
- ⚙️ Configurable scan interval for periodic updates
- 🎯 Support for both "termin" and "dienst" event types
- 📍 Includes location, contact, meeting points, and notes
- 👥 Personnel tracking for service events ("dienst")
- 🔄 Automatic refresh with configurable intervals
- 🌡️ Room reservation sensors (HiOrg material) for pre-heating rooms

## Installation

### HACS (Recommended)

1. Add this repository as a custom repository in HACS
2. Search for "HiOrg Calendar" in HACS
3. Click Install
4. Restart Home Assistant

### Manual Installation

1. Copy the `custom_components/hiorg_calendar` directory to your Home Assistant's `custom_components` directory
2. If the `custom_components` directory doesn't exist, create it in your Home Assistant configuration directory
3. Restart Home Assistant

Your directory structure should look like this:
```
config/
├── custom_components/
│   └── hiorg_calendar/
│       ├── __init__.py
│       ├── calendar.py
│       ├── config_flow.py
│       ├── const.py
│       ├── manifest.json
│       └── translations/
│           └── en.json
```

## Configuration

### Via UI (Recommended)

1. Go to **Settings** → **Devices & Services**
2. Click **+ Add Integration**
3. Search for "HiOrg Calendar"
4. Enter your configuration:
   - **Name**: A friendly name for your calendar (e.g., "ORGANISATION Calendar")
   - **Calendar URL**: The REST endpoint URL of your HiOrg calendar
   - **Scan interval (seconds)**: How often to update the calendar (default: 300 seconds = 5 minutes)

Example URL format:
```
https://www.hiorg-server.de/api.php?token=YOUR_TOKEN&method=calendar
```

5. Click **Submit**

### Reconfigure Integration

You can change the URL and scan interval at any time:

1. Go to **Settings** → **Devices & Services**
2. Find "HiOrg Calendar" and click **Configure**
3. Update:
   - **Calendar URL**: Change the REST endpoint URL
   - **Scan interval (seconds)**: Change the update frequency
4. Click **Submit**

The integration will reload with the new settings.

### Via YAML (Legacy)

While the integration supports UI configuration, you can also use YAML for advanced setups. However, the UI method is recommended.

## Usage

### Calendar Entity

Once configured, a calendar entity will be created with the name you specified during setup.

Entity ID format: `calendar.ORGANISATION_calendar`

### Accessing Events

#### Via Calendar Card

Add a calendar card to your dashboard:

```yaml
type: calendar
entities:
  - calendar.ORGANISATION_calendar
```

#### Via Automations

Trigger automations based on calendar events:

```yaml
automation:
  - alias: "Notify of upcoming TERMIN"
    trigger:
      - platform: calendar
        entity_id: calendar.ORGANISATION_calendar
        event: start
        offset: "-00:30:00"
    action:
      - service: notify.mobile_app
        data:
          title: "TERMIN starting soon"
          message: "{{ trigger.calendar_event.summary }} starts in 30 minutes"
```

#### Via Templates

Access event information in templates:

```yaml
sensor:
  - platform: template
    sensors:
      next_event:
        friendly_name: "Next Event"
        value_template: >
          {% set event = state_attr('calendar.ORGANISATION_calendar', 'message') %}
          {{ event if event else 'No upcoming events' }}
```

### Event Data Structure

Each calendar event includes:

- **Summary**: Event title (`verbez`)
- **Start/End**: Event date and time
- **Location**: Event location (`verort`)
- **Description**: Combined details including:
  - Event type (`typ`): "termin" or "dienst"
  - Meeting point (`treff`)
  - Contact person (`ansprech`)
  - Notes (`bemerkung`)
  - Personnel info (for "dienst" events)
  - Max registrations (`max_meldungen`)
  - Event URL

## Development

### Local Test Server

For development and testing, you can run a local test server that serves the sample calendar data:

```bash
cd ha-hiorg
python test_server.py
```

The test server will run on `http://0.0.0.0:8080/calendar` by default (accessible on all network interfaces).

Options:
- `-a, --address ADDRESS`: Specify the address to bind to (default: 0.0.0.0)
  - `0.0.0.0` - All network interfaces (accessible from other machines)
  - `127.0.0.1` - Localhost only (accessible only from this machine)
  - Specific IP - Bind to a specific network interface
- `-p, --port PORT`: Specify a different port (default: 8080)

Examples:
```bash
# Run on all interfaces (default)
python test_server.py

# Run on localhost only
python test_server.py --address 127.0.0.1

# Run on specific port
python test_server.py --port 8080

# Combine options
python test_server.py --address 192.168.1.100 --port 9000
```

Then configure the integration with URL: 
- Local: `http://localhost:8080/calendar`
- Remote: `http://YOUR_IP:8080/calendar`

### Sample Data

The integration includes a `sample.json` file with example calendar data. You can modify this file to test different scenarios.

To use your own data:
1. Get the JSON response from your HiOrg API endpoint
2. Replace the content of `sample.json` with your data
3. Restart the test server

### API Response Format

The HiOrg API should return JSON in the following format:

```json
{
  "Server": "HiOrg-Server",
  "success": true,
  "status": "200",
  "data": [
    {
      "sortdate": 1768741200,
      "enddate": 1768752000,
      "verort": "ORGANISATION Location",
      "treff": "Meeting Point Info",
      "ansprech": "KONTAKT Name",
      "verbez": "Event Title",
      "typ": "termin",
      "id": 12345678,
      "url": "https://www.hiorg-server.de/...",
      "max_meldungen": null,
      "bemerkung": "Additional notes"
    }
  ]
}
```

### Room Reservations (Heating)

HiOrg books rooms as **material**, not as appointments, and serves them from a
separate feed (`kalender_abo.php?ov=...&code=...`, JSON). Add that URL under
**Configure** → *Room reservation URL*, list the rooms (comma separated, exactly
as named in HiOrg) and set the *Heating lead time* (default 120 minutes).

For every room the integration creates a device with two binary sensors. They
are **not** shown on the calendar:

| Entity | On when |
|---|---|
| `binary_sensor.<room>_reserved` | the room is booked |
| `binary_sensor.<room>_heating` | from *lead time* before a booking until it ends |

The sensors switch exactly at those times (not on the next poll). Back-to-back
bookings keep them on. Attributes: `next_event`, `next_start`, `next_end`,
`next_heating_start`, `current_event`, `current_start`, `current_end`, `upcoming`.

Drive your thermostats from the `_heating` sensor: on `on` set one target
temperature, on `off` put the thermostat back into its automatic (schedule)
mode. A ready-made automation is in `configuration_example.yaml`.

If an appointment in the main calendar has the same name and an overlapping time
as a reservation, its description gets a `Rooms: ...` line.

### Event Types

- **termin**: Regular appointments/events
- **dienst**: Service/duty events (includes personnel tracking)

## Troubleshooting

### Integration not appearing

1. Ensure the `custom_components/hiorg_calendar` directory exists
2. Restart Home Assistant
3. Check logs for errors: **Settings** → **System** → **Logs**

### No events showing

1. Verify the API URL is correct and accessible
2. Check that the API returns `"success": true`
3. Ensure events exist in the date range you're viewing
4. Check the Home Assistant logs for errors

### Events not updating

1. Check the scan interval in integration options
2. Verify the API endpoint is responding
3. Look for error messages in the logs
4. Try reloading the integration

### Connection errors

1. Ensure Home Assistant can reach the API endpoint
2. Check firewall rules
3. Verify the URL format is correct
4. Test the endpoint with curl or a browser

## Technical Details

### Scan Interval

The integration polls the HiOrg API at regular intervals (default: 300 seconds). This is configurable through the integration options.

**Note**: Setting a very low scan interval may cause excessive API requests. The default of 5 minutes is recommended for most use cases.

### Date Handling

- All dates are stored as Unix timestamps in the API
- The integration converts timestamps to Home Assistant's datetime format
- Events without end dates are assigned a 1-hour duration
- All times are handled in UTC and converted to local time by Home Assistant

### Event Uniqueness

Events are uniquely identified by their `id` field from the HiOrg API.

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This integration is provided as-is for use with Home Assistant and HiOrg-Server.

## Support

For issues and feature requests, please use the GitHub issue tracker.

## Changelog

### Version 1.0.0
- Initial release
- Calendar entity support
- Configurable scan interval
- UI configuration flow
- Support for termin and dienst events