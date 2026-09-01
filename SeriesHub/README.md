# 🎬 Series Hub — Runtime Analytics

> A fast, client-side web application that calculates the total viewing time of your TV series watchlists and provides detailed runtime analytics.

Built entirely with Vanilla JavaScript and powered by the **TVmaze API**, Series Hub helps you track exactly how many days, hours, and minutes you've spent (or will spend) watching your favorite shows.

---

## ✨ Features

- 📊 **Detailed Runtime Analytics:** Calculates average episode length, total series runtime, and aggregate watchlist duration.
- 📝 **Custom Watchlists:** Create multiple lists manually or import them instantly via JSON.
- 🔄 **Smart Caching:** Saves API responses and created lists to `localStorage`, drastically reducing load times and preventing API rate limits.
- 🗂️ **Advanced Sorting:** Sort your shows by shortest/longest episodes, total runtime, episode count, or user ratings.
- ⚡ **Concurrency Control:** Built-in API request queues to handle large watchlists smoothly without triggering `429 Too Many Requests` errors.
- 🎨 **Skeleton Loading & UI:** Features a smooth, modern dark interface with skeleton screens during data fetching.

---

## 🚀 Live Demo

Check out the live app on GitHub Pages:  
👉 **https://MK-Mmd.github.io/RandomWebsites/SeriesHub**

---

## 🛠️ Usage

1. Open the app and click **+ New list**.
2. **Manual Entry:** Name your list and paste series titles separated by commas or new lines.
   - *Tip:* Use `Title (YYYY)` for remakes (e.g., `Utopia (2020)`) or `Title @ID` for an exact TVmaze ID.
3. **JSON Import:** Switch to the JSON tab to import structured list data in bulk.
4. Watch as the app fetches the metadata and calculates your total binge-watching time!

---

## 📦 Built With

- **Vanilla JavaScript (ES6+)** - Handled entirely client-side.
- **[TVmaze API](https://www.tvmaze.com/api)** - For fetching accurate show metadata and episode runtimes.
- **HTML/CSS** - Custom responsive styling with a dark cinematic theme.

---

## 📄 License

Distributed under the MIT License.