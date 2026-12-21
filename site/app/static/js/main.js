// Небольшие скрипты для сайта.

// Подсказки Bootstrap (элементы с data-bs-toggle="tooltip").
document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach((element) => {
    new bootstrap.Tooltip(element);
});

// Подтверждение удаления: формы с атрибутом data-confirm.
document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
        const question = form.getAttribute('data-confirm') || 'Вы уверены?';
        if (!window.confirm(question)) {
            event.preventDefault();
        }
    });
});
