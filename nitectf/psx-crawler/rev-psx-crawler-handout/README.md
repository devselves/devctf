# psx-crawler

Use of PCSX-Redux is preffered for this challenge as it lets us directly use the serial port of the PlayStation1 to connect to the bridge (that in real hardware would be running on a device like ESP32 connected to the PS1)

## PCSX-Redux Setup

To set up the communication with the server: 

- Goto `Configuration` > `Network`
- Enable Both `SIO1 Server` and `SIO1 Client`

Setting up SIO1 Server:

- Port to the same localhost port that bridge link uses. For eg: `6699` if bridge uses 127.0.0.1:6699

Setting up SIO1 Client:

- Host to the server host provided in the challenge description. For eg: `game.example.com`
- Port to the server port provided in the challenge description. For eg: `7777`
