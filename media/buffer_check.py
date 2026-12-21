"""Shows what the saved Buffer key can see: its organizations and channels (name and network). Posts nothing.
Usage (goldcandle-buffer-check.yml): BUFFER_API_KEY=... python media/buffer_check.py"""
import json, os, sys
import publish

def main(send=publish.http):
    key = os.environ.get("BUFFER_API_KEY", "")
    if not key:
        print("No BUFFER_API_KEY in the goldcandle-publish environment yet."); return 1
    orgs = publish.buffer_call(send, key, "query { account { organizations { id name } } }").get("account", {}).get("organizations") or []
    found = 0
    for org in orgs:
        chans = publish.buffer_call(send, key, "query($i: ChannelsInput!) { channels(input: $i) { id name service isQueuePaused } }",
                                    {"i": {"organizationId": org["id"]}}).get("channels") or []
        for c in chans:
            print(json.dumps({"organization": org.get("name"), "channel": c.get("name"), "network": c.get("service"),
                              "queue_paused": c.get("isQueuePaused")}))
            found += c.get("service") == "tiktok"
    print("TikTok channel connected in Buffer." if found else "No TikTok channel in Buffer yet.")
    return 0 if found else 1

if __name__ == "__main__":
    sys.exit(main())
