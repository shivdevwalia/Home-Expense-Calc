import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { AuthForm } from "@/components/auth-form";
const navigation = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => navigation }));
afterEach(() => {
  vi.restoreAllMocks();
  navigation.replace.mockReset();
});
describe("authentication form", () => {
  it("submits credentials to backend and opens dashboard on success", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        json: async () => ({ detail: "Sign in to continue" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ user: { id: "1" } }),
      });
    vi.stubGlobal("fetch", fetchMock);
    render(<AuthForm />);
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "review@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "test-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard"),
    );
    expect(fetchMock.mock.calls[1][0]).toBe("/api/auth/login");
    expect(JSON.parse(fetchMock.mock.calls[1][1].body).email).toBe(
      "review@example.com",
    );
  });
  it("shows backend validation errors without pretending to sign in", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: false,
          json: async () => ({ detail: "Sign in to continue" }),
        })
        .mockResolvedValueOnce({
          ok: false,
          json: async () => ({ detail: "Incorrect email or password" }),
        }),
    );
    render(<AuthForm />);
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "review@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "wrong" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByText("Incorrect email or password");
    expect(navigation.replace).not.toHaveBeenCalled();
  });
});

it("offers a replacement link when the reset code is missing", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(<AuthForm mode="reset-password" />);
  fireEvent.change(screen.getByLabelText("New password"), {
    target: { value: "test-password" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Update password" }));
  expect(screen.getByRole("alert")).toHaveTextContent("missing its reset code");
  expect(
    screen.getByRole("link", { name: "Request a new recovery link" }),
  ).toHaveAttribute("href", "/forgot-password");
  expect(fetchMock).not.toHaveBeenCalled();
});
