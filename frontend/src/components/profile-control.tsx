"use client";
import { useEffect, useRef, useState } from "react";
import { UserRound, X } from "lucide-react";
import { Button } from "@/components/ui/button";
export function ProfileControl({ csrf }: { csrf: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false),
    [image, setImage] = useState<string | null>(null),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    previous = useRef<string | null>(null);
  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);
  async function load() {
    const r = await fetch("/api/profile/avatar");
    if (previous.current) URL.revokeObjectURL(previous.current);
    if (r.ok) {
      const url = URL.createObjectURL(await r.blob());
      previous.current = url;
      setImage(url);
    } else {
      previous.current = null;
      setImage(null);
    }
  }
  useEffect(() => {
    void load();
    return () => {
      if (previous.current) URL.revokeObjectURL(previous.current);
    };
  }, []);
  async function save(file?: File) {
    if (file && file.size > 2 * 1024 * 1024) {
      setMessage("Choose an image under 2 MB.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const body = new FormData();
      if (file) body.set("file", file);
      const r = await fetch("/api/profile/avatar", {
        method: file ? "PUT" : "DELETE",
        headers: { "x-csrf-token": csrf },
        body: file ? body : undefined,
      });
      if (!r.ok) {
        const b = await r.json();
        throw Error(typeof b.detail === "string" ? b.detail : "Upload failed");
      }
      await load();
      setMessage(file ? "Profile image updated." : "Profile image removed.");
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <button
        className="mb-3 grid h-10 w-10 place-items-center overflow-hidden rounded-full bg-[#edf0e5]"
        aria-label="Manage profile image"
        onClick={() => setOpen(true)}
      >
        {image ? (
          <img
            src={image}
            alt="Your avatar"
            className="h-full w-full object-cover"
          />
        ) : (
          <UserRound size={20} />
        )}
      </button>
      <dialog
        ref={dialog}
        onClose={() => setOpen(false)}
        className="m-auto w-full max-w-md rounded-2xl border-0 bg-white p-0 text-[#263c2f] backdrop:bg-black/30"
        aria-label="Profile image"
      >
        <section className="card w-full max-w-md">
          <div className="flex items-center justify-between">
            <h2>Your profile image</h2>
            <button
              aria-label="Close profile image dialog"
              onClick={() => setOpen(false)}
            >
              <X size={18} />
            </button>
          </div>
          <p className="muted mt-3">
            JPG, PNG or WebP · up to 2 MB and four megapixels. Images are
            resized and metadata is removed.
          </p>
          <label className="my-5">
            Choose an image
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              disabled={busy}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void save(f);
              }}
            />
          </label>
          <p role="status" className="muted mb-4">
            {busy ? "Saving image…" : message}
          </p>
          {image && (
            <Button disabled={busy} variant="outline" onClick={() => save()}>
              Remove avatar
            </Button>
          )}
        </section>
      </dialog>
    </>
  );
}
