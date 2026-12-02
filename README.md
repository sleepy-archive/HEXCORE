# HEXCORE // SECURE TERMINAL
### "Why do real security tools look so boring?"


![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)
![Pygame](https://img.shields.io/badge/Pygame-CE-green?style=flat&logo=python)
![Security](https://img.shields.io/badge/Security-AES--GCM-red?style=flat&logo=lock)
![Sprint](https://img.shields.io/badge/Status-72h_Speedrun-orange?style=flat&logo=clock)


---

## 🎨 The Eye Candy

<p align="center">
  <img src="assets/demo_login.png" width="45%" alt="Secure Login Screen" style="border-radius: 5px;">
  &nbsp; &nbsp;
  <img src="assets/demo_picker.png" width="45%" alt="Custom File Picker" style="border-radius: 5px;">
</p>

<p align="center">
  <img src="assets/demo_action.png" width="94%" alt="Encryption in Progress" style="border-radius: 5px;">
</p>

*The UI runs on a separate thread from the encryption logic. This means the animations (floating hexes, progress bars) stay smooth at 60FPS even while the backend is crunching 1GB+ files.*

---

## 🛠️ Installation & Usage

1.  **Clone the Repository**
    ```bash
    git clone [https://github.com/sleepy-archive/HEXCORE.git](https://github.com/sleepy-archive/HEXCORE.git)
    cd HEXCORE
    ```

2.  **Install Dependencies**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run the System**
    ```bash
    python hex_core.py
    ```

4.  **⚠️ Note:** By default, the app runs in **Demo Mode** (PIN: `1234`).
    - *Yeah, yeah, training wheels on.* Ideally, this would start with a custom key right away, but to keep things frictionless for quick testing, it defaults to `1234`. Set `HEX_ADMIN_PIN` whenever you want to swap in your own PIN.

---

## <img src="assets/anime_oops.gif" height="30" width="30" style="vertical-align:middle"/> Developer's Log

This project started out as an early learning build while getting my feet wet with software development, and I plan to keep evolving and refactoring it over time. By the time graduation rolls around, the goal is to turn this into something much closer to production-grade.

Also, run any encryption or decryption (test files or otherwise) at your own risk! If you're mostly here to poke around the UI and visuals, feel free to swap in a mock backend and enjoy the HUD without betting your most precious secrets on an early-stage build.

## ⚖️ License

Distributed under the MIT License. See `LICENSE` for more information.
