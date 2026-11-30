/**
 * Application installation wizard.
 * Registers Bitrix24 event handlers and completes installation.
 */

const statusElement = document.getElementById("installation-status");

if (!statusElement) {
    console.error("Installation status element was not found.");
} else if (typeof BX24 === "undefined" || !BX24) {
    statusElement.textContent =
        "Не удалось загрузить библиотеку Bitrix24. Обновите страницу.";
    console.error("Bitrix24 JavaScript library is unavailable.");
} else {
    let installationFinished = false;

    function finishInstallation() {
        if (installationFinished) {
            return;
        }

        installationFinished = true;
        BX24.installFinish();
    }

    function getEventHandlerUrl() {
        const applicationPath = window.location.pathname.replace(
            /\/install\/?$/,
            ""
        );

        return new URL(
            applicationPath + "/events/bitrix24",
            window.location.origin
        ).toString();
    }

    function callBitrixMethod(method, params) {
        return new Promise(function (resolve, reject) {
            BX24.callMethod(method, params, function (result) {
                if (result.error()) {
                    reject(
                        new Error(
                            method + ": " + result.error_description()
                        )
                    );
                    return;
                }

                resolve(result.data());
            });
        });
    }

    async function ensureEventHandler(eventName, handlerUrl) {
        const handlers = await callBitrixMethod("event.get", {});

        const alreadyRegistered = handlers.some(function (handler) {
            return (
                handler.event === eventName &&
                handler.handler === handlerUrl
            );
        });

        if (alreadyRegistered) {
            return;
        }

        const registered = await callBitrixMethod("event.bind", {
            event: eventName,
            handler: handlerUrl,
        });

        if (registered !== true) {
            throw new Error(
                "Bitrix24 did not confirm registration of " + eventName
            );
        }
    }

    // Wait until Bitrix24 SDK receives authorization and portal data.
    BX24.init(async function () {
        try {
            statusElement.textContent =
                "Регистрация обработчиков событий Bitrix24...";

            const handlerUrl = getEventHandlerUrl();

            await ensureEventHandler("ONAPPINSTALL", handlerUrl);
            await ensureEventHandler("ONAPPUNINSTALL", handlerUrl);

            statusElement.textContent =
                "Обработчики зарегистрированы. Завершение установки...";

            // Complete installation only after successful registration.
            finishInstallation();
        } catch (error) {
            console.error("Application installation failed.", error);

            statusElement.textContent =
                "Не удалось завершить установку приложения. " +
                "Проверьте подключение и попробуйте обновить страницу.";

            // Do not finish installation when registration has failed.
        }
    });
}
