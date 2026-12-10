const form = document.getElementById("login-form");
const submit = document.getElementById("submit");
const errorBox = document.getElementById("error");

form.addEventListener("submit", async event => {
    event.preventDefault();

    submit.disabled = true;
    submit.textContent = "Authenticating...";
    errorBox.hidden = true;

    try {
        const response = await fetch("/api/auth/login", {
            method: "POST",
            credentials: "same-origin",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: document.getElementById("username").value,
                password: document.getElementById("password").value
            })
        });

        if (!response.ok) {
            throw new Error(
                response.status === 401
                    ? "Invalid username or password."
                    : "Unable to sign in. Please try again."
            );
        }

        window.location.replace("/");

    } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
    } finally {
        document.getElementById("password").value = "";
        submit.disabled = false;
        submit.textContent = "Sign in";
    }
});
