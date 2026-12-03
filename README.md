# Satellite Devices — Channel Editor transponder list

The list the Satellite Devices — Channel Editor app downloads to update a receiver file with new
transponders. Two small XML documents, nothing else is served.

| File | What it is |
| --- | --- |
| `tplist.xml` | The list itself: every satellite with its transponders |
| `version.xml` | The version document the app asks for once when it opens |

Current content: 81 satellites, 2319 transponders, dated 2026-12-03.

## Addresses the app uses

Publish this repository with GitHub Pages (Settings, Pages, deploy from branch,
root folder). The two addresses are then:

    https://<account>.github.io/channel-editor-list/tplist.xml
    https://<account>.github.io/channel-editor-list/version.xml

and they go into `src/com/programstec/channeleditor/TpConfig.java`:

```java
public static final String LIST_URL = "https://<account>.github.io/channel-editor-list/tplist.xml";
public static final String VERSION_URL = "https://<account>.github.io/channel-editor-list/version.xml";
```

Two lines, nothing else changes. Until they are filled in the app offers the
public site as its only download source and makes no version check.

### The host must serve these files as XML

The app refuses a reply whose content type does not contain `xml`, so it never
tries to read a page or an error message as a list. GitHub Pages serves `.xml`
as `application/xml`, which is correct. Two cases that are not:

- `raw.githubusercontent.com` serves `.xml` as `text/plain`, so the app would
  refuse the list. Do not use the raw address.
- jsDelivr (`cdn.jsdelivr.net/gh/...`) does serve `application/xml`, but caches
  a file for up to 12 hours, so a new list can take half a day to appear. It
  works as a fallback, not as the first choice.

## Schema

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tplist version="1" date="2026-12-03" satellites_version="1" transponders_version="1">
  <satellite position="7.0W" name="Nile Sat">
    <tp freq="11727" sr="27500" pol="H"/>
  </satellite>
</tplist>
```

- `version` is the list's own number, for people.
- `date` is the day the content was last changed.
- `satellites_version` goes up by one whenever a satellite is added or removed.
- `transponders_version` goes up by one whenever a transponder is added, removed
  or changed. The app compares these two numbers with the ones it last told him
  about; a bigger number is what makes it speak. Never lower them.

Each `<satellite>` needs:

- `position`: the orbital position, `7.0W`, `13.0E`, `0.8W`. This is the only
  thing used to match a satellite. A satellite is never matched by its name.
- `name`: what the app shows, and the name a new satellite gets if the file does
  not have that position yet. Taken from the receiver, so some are out of date
  (Eutelsat W3 rather than Eutelsat 7B). Change one freely, nothing matches on it.

Each `<tp>` needs:

- `freq`: MHz, 1000 to 40000.
- `sr`: kSym/s, 1000 to 60000.
- `pol`: `H`, `V`, `L` or `R`.

`std` (`DVB-S`, `DVB-S2`) and `updated` (a date) are allowed and optional; the
app reads them but nothing depends on them. A transponder is identified by its
position, frequency and polarity together, so the symbol rate can be corrected
without the app seeing a different transponder. Frequency and polarity are what
tell the app "this transponder is already in the file"; the symbol rate is a
parameter it updates when it differs.

A transponder with no polarity is dropped by the app rather than guessed, and a
document with no usable transponder at all is refused, so both mistakes fail
here instead of on his phone.

## Changing the list

1. Edit `tplist.xml`.
2. Raise `transponders_version` (or `satellites_version`) in **both**
   `tplist.xml` and `version.xml`, and set the same `date` in both.
3. Run `python3 check.py`. It must print `OK`.
4. Commit and push.

The check applies the same rules the app applies, so a list that passes it is a
list the app will read.

## Rebuilding the list from a receiver file

`build_from_nsvc.py` builds `tplist.xml` from an `.nsvc` database, for the
first version or after a big scan. It reads the file, never writes it, and keeps
only transponders with a real frequency, symbol rate and polarity:

    python3 build_from_nsvc.py /path/to/SVC_xxxxxx.nsvc \
        --satellites-version 2 --transponders-version 7 --date 2026-12-10

Satellites with no orbital position in the file (Cable, Terrestrial, IP NETWORK,
User 01 to 21, beoutQ) are left out, because a position is what the app matches
on. A leading receiver numbering such as `7= ` is stripped from the names.

The first version was built this way from the receiver's own database, so
merging it into that same file changes nothing: no new transponder, no change,
and 1412 transponders it has and the list does not are shown and left alone.
