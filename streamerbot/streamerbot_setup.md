# Streamer.bot Integration Guide

To connect the **RAG Auto-DC** system to your YouTube Live stream, follow these steps in Streamer.bot:

## 1. Setup Your Variable
1.  Go to the **Globals** tab.
2.  Add a variable named `deathCount` and set it to `0`.

## 2. Create the "AI Death Response" Action
1.  Go to the **Actions** tab and create a new Action named `AI Death Response`.
2.  Add a sub-action: **YouTube -> Chat -> Send Message**.
3.  In the message, use: `Death #%deathCount%! The Sage says: %aiResponse%`

## 3. The C# Bridge (Optional - if not using the Python Watcher)
If you want Streamer.bot to handle the API call directly when you press a hotkey (instead of the automatic watcher), add an **Execute C# Code** sub-action with this logic:

```csharp
using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json;

public class CPHInline
{
    private static readonly HttpClient client = new HttpClient();

    public bool Execute()
    {
        var count = CPH.GetGlobalVar<int>("deathCount");
        count++;
        CPH.SetGlobalVar("deathCount", count);

        // Call the RAG API
        var payload = new {
            death_count = count,
            game_name = "Elden Ring",
            location = "Stormveil Castle"
        };

        var content = new StringContent(JsonConvert.SerializeObject(payload), Encoding.UTF8, "application/json");
        
        try {
            var response = client.PostAsync("http://localhost:8000/on_death", content).Result;
            var resultStr = response.Content.ReadAsStringAsync().Result;
            dynamic result = JsonConvert.DeserializeObject(resultStr);
            
            CPH.SetArgument("aiResponse", (string)result.ai_message);
            return true;
        } catch (Exception ex) {
            CPH.LogInfo("API Error: " + ex.Message);
            CPH.SetArgument("aiResponse", "The Sage is sleeping...");
            return true;
        }
    }
}
```

## 4. Automation via Watcher
The `watcher/death_detector.py` script is designed to run alongside Streamer.bot.
1.  When it detects a death, it tells the **Backend API**.
2.  *Future Step:* We can configure the Backend to send a command TO Streamer.bot via its **WebSocket API** to post the message automatically.

---
**Note:** Make sure to install `Newtonsoft.Json` in your Streamer.bot settings if it's not already there.
