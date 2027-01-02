"use client";
import { useEffect, useRef, useState } from "react";
import { UserRound, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import styles from "./account.module.css";

export function ProfileControl({ csrf }: { csrf: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false),
    [image, setImage] = useState<string | null>(null),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    request = useRef(0),
    previous = useRef<string | null>(null);
  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);
  async function load() {
    const ticket = ++request.current;
    try {
      const r = await fetch("/api/profile/avatar");
      if (!r.ok && r.status !== 404) throw Error();
      const blob = r.ok && r.status !== 204 ? await r.blob() : null;
      if (ticket !== request.current) return;
      if (previous.current) URL.revokeObjectURL(previous.current);
      previous.current = blob ? URL.createObjectURL(blob) : null;
      setImage(previous.current);
      return true;
    } catch {
      if (ticket === request.current)
        setMessage(
          "Couldn’t load your profile image. Reload the page to try again.",
        );
      return false;
    }
  }
  useEffect(() => {
    void load();
    return () => {
      request.current++;
      if (previous.current) URL.revokeObjectURL(previous.current);
    };
  }, []);
  async function save(file?: File) {
    if (file && file.size > 2 * 1024 * 1024) {
      setMessage("Choose an image of 2 MB or less.");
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
        const b = await r.json().catch(() => ({}));
        throw Error(
          typeof b.detail === "string"
            ? b.detail
            : "Couldn’t save the change. Try again.",
        );
      }
      if (!(await load())) return;
      setMessage(file ? "Profile image updated." : "Profile image removed.");
    } catch (e) {
      setMessage(
        e instanceof TypeError
          ? "Check your connection and try again."
          : (e as Error).message,
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <button
        className={`${styles.profile} mb-3 grid place-items-center overflow-hidden rounded-full bg-[#e3efea]`}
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
        className={`${styles.dialog} m-auto rounded-2xl bg-white p-0 backdrop:bg-black/30`}
        aria-label="Profile image"
      >
        <section className="p-5">
          <div className="flex items-center justify-between">
            <h2>Your profile image</h2>
            {image && (
              <img
                src={image}
                alt="Current profile image"
                className="ml-auto size-12 rounded-full object-cover"
              />
            )}
            <button
              className="grid place-items-center"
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
                e.target.value = "";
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
