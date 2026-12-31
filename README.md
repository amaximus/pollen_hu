[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg)](https://github.com/hacs/integration)

<p><a href="https://www.buymeacoffee.com/6rF5cQl" rel="nofollow" target="_blank"><img src="https://camo.githubusercontent.com/c070316e7fb193354999ef4c93df4bd8e21522fa/68747470733a2f2f696d672e736869656c64732e696f2f7374617469632f76312e7376673f6c6162656c3d4275792532306d6525323061253230636f66666565266d6573736167653d25463025394625413525413826636f6c6f723d626c61636b266c6f676f3d6275792532306d6525323061253230636f66666565266c6f676f436f6c6f723d7768697465266c6162656c436f6c6f723d366634653337" alt="Buy me a coffee" data-canonical-src="https://img.shields.io/static/v1.svg?label=Buy%20me%20a%20coffee&amp;message=%F0%9F%A5%A8&amp;color=black&amp;logo=buy%20me%20a%20coffee&amp;logoColor=white&amp;labelColor=b0c4de" style="max-width:100%;"></a></p>

# Home Assistant custom component for pollen information in Hungary

This custom component gathers pollen information in Hungary from [NNGYK](https://ugyvitel.nngyk.gov.hu/kornyezetegeszsegugy/).

The state of the sensor will be the level of most dominant pollen. The name of the pollen with highest concentration level
will also be added into dedicated attributes.

The sensor will also report in an attribute the values of all other pollens.

#### Installation
The easiest way to install it is through [HACS (Home Assistant Community Store)](https://github.com/hacs/integration),
search for <i>Pollen information Hungary</i> in the Integrations.<br />

#### Configuration
Go to Settings > Devices & services > Add integration, and search for <i>Pollen Information Hungary</i>.

| Setting | Default | Description |
| :---- | :------- | :----------- |
| Town | `Budapest` | monitoring station to report pollens for |
| Pollens | all | pollens to follow. Leave empty to follow all of them. |
| List all dominant pollens | off | name all pollens sharing the highest level, instead of only the first one |
| Verify SSL certificate | on | control SSL verification. This is useful when CA store update with new root/intermediate certificates is problematic. WARNING: turning this off is a security breach. |

The settings can be changed later with the Reconfigure option of the integration. Several towns can be added.

Each town gets a summary sensor with the level of the dominant pollen, and one sensor for each pollen followed.
Levels are daily averages: 0 (not present), 1 (low), 2 (medium), 3 (high), 4 (very high). They are published on the
following day or later, so the sensors show the last published day, given in the `date` attribute.
The state of the sensors is `unknown` when nothing has been published in the last 7 days or the station reports no data,
usually during winter, and `unavailable` when the source cannot be reached. In the `pollens` attribute of the summary sensor, pollens without data
(`nincs-adat`) have the value -1.

#### Migrating from YAML
Sensors defined in `configuration.yaml` are imported automatically, keeping their names. Once imported, remove them from
`configuration.yaml`.

Note that the state used to be `0` when there was no data. Automations and cards relying on this need to be adjusted.

#### Lovelace UI
There is a Lovelace custom card related to this component at [https://github.com/amaximus/pollen-hu-card](https://github.com/amaximus/pollen-hu-card).

If you want to show only the dominant pollen you may skip using the pollen-hu-card and use the following:

```
type: conditional
conditions:
  - condition: numeric_state
    entity: sensor.pollen
    above: 2
card:
  type: custom:button-card
  icon: mdi:blur
  size: 30px
  styles:
    label:
      - font-size: 90%
    card:
      - height: 80px
    icon:
      - color: red
  label: >
    [[[
      var pollen = states['sensor.pollen'].attributes.dominant_pollen;
      return pollen;
    ]]]
  show_label: true
  show_name: false
  entity: sensor.pollen
  color_type: icon
```

#### Custom Lovelace card example:<br />
![Pollen information above medium concentration](https://raw.githubusercontent.com/amaximus/pollen_hu/main/pollen1.png)

## Thanks

Thanks to all the people who have contributed!

[![contributors](https://contributors-img.web.app/image?repo=amaximus/pollen_hu)](https://github.com/amaximus/pollen_hu/graphs/contributors)
