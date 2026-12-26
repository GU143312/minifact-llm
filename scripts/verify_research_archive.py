"""Keep the original archive-check command and its JSON output stable."""
if __name__ == "__main__":
    from replay import verify

    verify(["archive"])
