import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ProfileControl } from "@/components/profile-control";

afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(HTMLDialogElement.prototype, "showModal");
  Reflect.deleteProperty(HTMLDialogElement.prototype, "close");
});

it("recovers from a failed avatar load and accepts a retry of the same file", async () => {
  const fetchMock = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Network error"))
    .mockResolvedValueOnce({
      ok: false,
      json: async () => ({ detail: "Try the upload again." }),
    })
    .mockResolvedValueOnce({ ok: true })
    .mockResolvedValueOnce({ ok: true, blob: async () => new Blob() });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("URL", {
    createObjectURL: () => "blob:profile",
    revokeObjectURL: vi.fn(),
  });
  // jsdom does not implement the native dialog methods.
  Object.assign(HTMLDialogElement.prototype, {
    showModal(this: HTMLDialogElement) {
      this.open = true;
    },
    close(this: HTMLDialogElement) {
      this.open = false;
    },
  });
  const { unmount } = render(<ProfileControl csrf="token" />);
  fireEvent.click(screen.getByLabelText("Manage profile image"));
  await screen.findByText(/Couldn’t load your profile image/);
  const input = screen.getByLabelText("Choose an image");
  const file = new File(["avatar"], "photo.png", { type: "image/png" });
  fireEvent.change(input, { target: { files: [file] } });
  await screen.findByText("Try the upload again.");
  expect(input).toBeEnabled();
  fireEvent.change(input, { target: { files: [file] } });
  await screen.findByText("Profile image updated.");
  expect(screen.getByAltText("Your avatar")).toHaveAttribute(
    "src",
    "blob:profile",
  );
  unmount();
  expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:profile");
});
