# ZView MCP, a Zephyr RTOS runtime view for your agents

ZView MCP for your agents! Real-time Zephyr RTOS observability over SWD, served for AI-aided debugging.

**Let your agent read the target.** ZView MCP serves [ZView](https://github.com/wkhadgar/zview)'s readings of a running Zephyr target to any MCP client: threads, stacks, CPU shares, heaps, semaphores, mutexes, queues, slabs, work queues and timers, read from the kernel's own structures over the debug probe.

*No UART, no RTT, and no manual code changes. Just Kconfig, your probe, and an MCP client.*

> **Using ZView from a west workspace?** Fetch ZView MCP as a ZView plugin, as the [ZView documentation](https://github.com/wkhadgar/zview/blob/main/README.md) shows.

---

## Prerequisites

Any Zephyr build works, and a few Kconfig options add to what ZView can show. The `zview` snippet that sets them ships with ZView's west module, not with the pip packages, so set them in your `prj.conf` as listed in ZView's [prerequisites](https://github.com/wkhadgar/zview/blob/main/README.md#prerequisites).

ZView MCP needs Python 3.10 or later and ZView 0.30.1 or later, in the same environment.

## Installation

```
pip install zview-mcp
```

## How to Use

Any MCP client that starts stdio servers can run it. The server takes no arguments: the agent names the target with `zview_open`. Most clients take it as:

```json
{
  "mcpServers": {
    "zview": { "command": "zview-mcp" }
  }
}
```

In a west workspace with ZView MCP fetched as a ZView plugin, use `"command": "west", "args": ["zview-mcp"]`, started from the workspace.

Then ask, for example: "Open the board, ELF build/zephyr/zephyr.elf, runner pyocd, target rp2350. Which thread has the least stack left?"

`zview_open` takes what `zview live` takes: an ELF and a probe (`runner` gdb, jlink, nrfutil or pyocd, with its `runner_target`), or a `build_dir` to read them from, or a `recording` to replay.

## Tools

| Tool | What it does |
| --- | --- |
| `zview_open` | Open a target or a recording. Opening again replaces it. |
| `zview_status` | Live or replay, poll status, last fault, the groups found, what the Kconfig leaves out |
| `zview_catalog` | Every field a row carries: its type, unit and meaning. Needs no open target. |
| `zview_select` | Read only the rows a pattern line matches, as ZView's `--match` takes it |
| `zview_rows` | The latest rows of one group, trimmed to the fields asked for |
| `zview_history` | One row's samples over its last frames |
| `zview_wait` | Block until a row meets a field comparison, or a timeout |
| `zview_detail` | Read one row in full from the next frame on |
| `zview_read_symbol` | Read one global variable, decoded from its DWARF type |
| `zview_poll` | Start or stop the poll, set its period or the CPU usage window |
| `zview_step` | Move a paused recording forward |
| `zview_refresh` | Find threads and objects again |
| `zview_reattach` | Reload the ELF and reconnect after a reflash or a lost target. |

<details>
<summary><strong>What an agent can do</strong></summary>
<br>

- Ask point questions: which thread has the least stack left, who holds a mutex, how full a queue is.
- Look at the recent past: a row's last 256 frames, as the poll read them.
- Wait for a condition, checked on every frame: `free_bytes < 100` on any heap named `bench_*`, for up to 60 s.
- Read any global variable of the firmware, decoded from its DWARF type.
- Search a zview recording: a wait reads it forward until its condition holds.

Every answer says how fresh it is and whether the target is still reachable, so stale readings are never passed off as current.

</details>

<details>
<summary><strong>Limits</strong></summary>
<br>

- One target, one client. The probe is exclusive, so `zview live` cannot attach while the server holds it.
- stdio only.
- A recording opens paused. A wait or `zview_step` moves it.
- Symbol reads are live only, at most 4096 bytes, and read on the call, not each frame.
- Readings are sampled at the poll period: a change that comes and goes between two polls is not seen.

</details>

Feel free to open an [issue](https://github.com/zano-systems/zview-mcp/issues) if you feel like this has some potential!
