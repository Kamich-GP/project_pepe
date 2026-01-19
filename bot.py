# Основная логика бота
import telebot
import buttons
import database


# Создаем объект бота
bot = telebot.TeleBot('TOKEN')
# Временные данные
users = {}
group_id = "GROUP_ID"

# Обработчик команды /start
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    if database.check_user(user_id):
        bot.send_message(user_id, 'Добро пожаловать!', reply_markup=telebot.types.ReplyKeyboardRemove())
        bot.send_message(user_id, 'Выберите пункт меню:', reply_markup=buttons.main_menu(database.get_pr_buttons()))
    else:
        bot.send_message(user_id, 'Здравствуйте! Начнем регистрацию!'
                                  'Напишите свое имя',
                         reply_markup=telebot.types.ReplyKeyboardRemove())
        # Переход на этап получения имени
        bot.register_next_step_handler(message, get_name)

# Этап получения имени
def get_name(message):
    user_id = message.from_user.id
    user_name = message.text
    bot.send_message(user_id, 'Отлично! Теперь отправьте свой номер!',
                     reply_markup=buttons.num_button())
    # Переход на этап получения номера
    bot.register_next_step_handler(message, get_num, user_name)

# Этап получения номера
def get_num(message, user_name):
    user_id = message.from_user.id
    if message.contact:
        user_num = message.contact.phone_number
        database.register(user_id, user_name, user_num)
        bot.send_message(user_id, 'Регистрация прошла успешно!',
                         reply_markup=telebot.types.ReplyKeyboardRemove())
    else:
        bot.send_message(user_id, 'Отправьте номер по кнопке!')
        # Возвращение на этап получения номера
        bot.register_next_step_handler(message, get_num, user_name)

# Обработчик выбора кол-ва товара
@bot.callback_query_handler(lambda call: call.data in ['increment', 'decrement', 'back', 'to_cart'])
def choose_pr_count(call):
    user_id = call.message.chat.id
    if call.data == 'increment':
        user_count = users[user_id]['product_count'] # Достаем текущее кол-во товара пользователя
        stock = database.get_exact_pr(users[user_id]['product_id'])[3] # Кол-во товара на складе
        if user_count < stock:
            bot.edit_message_reply_markup(chat_id=user_id, message_id=call.message.message_id,
                                          reply_markup=buttons.choose_count(stock, 'increment', user_count))
            users[user_id]['product_count'] += 1
    elif call.data == 'decrement':
        user_count = users[user_id]['product_count']  # Достаем текущее кол-во товара пользователя
        stock = database.get_exact_pr(users[user_id]['product_id'])[3]  # Кол-во товара на складе
        if 1 < user_count:
            bot.edit_message_reply_markup(chat_id=user_id, message_id=call.message.message_id,
                                          reply_markup=buttons.choose_count(stock, 'decrement', user_count))
            users[user_id]['product_count'] -= 1
    elif call.data == 'to_cart':
        user_product = database.get_exact_pr(users[user_id]['product_id'])[1] # Достаем название товара
        user_count = users[user_id]['product_count']
        database.add_to_cart(user_id, user_product, user_count)
        bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
        bot.send_message(user_id, 'Товар успешно помещен в корзину!',
                         reply_markup=buttons.main_menu(database.get_pr_buttons()))
    elif call.data == 'back':
        bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
        bot.send_message(user_id, 'Возвращаю вас в главное меню!',
                         reply_markup=buttons.main_menu(database.get_pr_buttons()))

# Корзина
@bot.callback_query_handler(lambda call: call.data in ['cart', 'order', 'clear'])
def cart_handle(call):
    user_id = call.message.chat.id
    if call.data == 'cart':
        text = 'Ваша корзина:\n\n'
        total = 0
        user_cart = database.show_cart(user_id)
        if user_cart:
            for i in user_cart:
                text += (f'Товар: {i[1]}\n'
                         f'Количество: {i[-1]}\n\n')
                total += database.get_exact_price(i[1]) * i[-1]
            text += f'Итого: {total}сум'
            bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
            bot.send_message(user_id, text, reply_markup=buttons.cart_buttons())
    elif call.data == 'clear':
        database.clear_cart(user_id)
        bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
        bot.send_message(user_id, 'Корзина очищена!', reply_markup=buttons.main_menu(database.get_pr_buttons()))
    elif call.data == 'order':
        text = (f'Новый заказ!\n'
                f'Клиент: @{call.message.chat.username}\n\n')
        total = 0
        user_cart = database.show_cart(user_id)
        if user_cart:
            for i in user_cart:
                text += (f'Товар: {i[1]}\n'
                         f'Количество: {i[-1]}\n\n')
                total += database.get_exact_price(i[1]) * i[-1]
            text += f'Итого: {total}сум'
            bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
            bot.send_message(user_id, 'Для получения заказа, отправьте свою локацию!',
                             reply_markup=buttons.loc_button())
            # Переход на этап получения локации
            bot.register_next_step_handler(call.message, get_loc, text)

# Этап получения локации
def get_loc(message, text):
    user_id = message.from_user.id
    if message.location:
        database.make_order(user_id)
        bot.send_message(group_id, text)
        bot.send_location(group_id, longitude=message.location.longitude, latitude=message.location.latitude)
        bot.send_message(user_id, 'Ваш заказ успешно оформлен! С вами скоро свяжутся!',
                         reply_markup=telebot.types.ReplyKeyboardRemove())
        start(message)
    else:
        bot.send_message(user_id, 'Отправьте локацию по кнопке!')
        # Возвращение на этап получения локации
        bot.register_next_step_handler(message, get_loc, text)

# Обработчик выбора товара
@bot.callback_query_handler(lambda call: int(call.data) in [i[0] for i in database.get_all_pr()])
def choose_product(call):
    user_id = call.message.chat.id
    # Достаем данные из БД
    pr_info = database.get_exact_pr(int(call.data))
    if pr_info[3] > 0:
        bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
        bot.send_photo(user_id, photo=pr_info[-1],
                       caption=f'{pr_info[1]}\n\n'
                               f'Описание: {pr_info[2]}\n'
                               f'Кол-во на складе: {pr_info[3]}\n'
                               f'Цена: {pr_info[4]}сум',
                       reply_markup=buttons.choose_count(pr_info[3]))
        users[user_id] = {'product_id': int(call.data), 'product_count': 1}
    else:
        bot.delete_message(chat_id=user_id, message_id=call.message.message_id)
        bot.send_photo(user_id, photo=pr_info[-1],
                       caption=f'{pr_info[1]}\n\n'
                               f'Описание: {pr_info[2]}\n'
                               f'Кол-во на складе: НЕТ В НАЛИЧИИ\n'
                               f'Цена: {pr_info[4]}сум',
                       reply_markup=buttons.back_button())

# Запуск бота
bot.polling(non_stop=True)
