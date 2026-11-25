import os
from nyaapy.nyaasi.nyaa import Nyaa
from InquirerPy import inquirer, get_style
from InquirerPy.base.control import Choice, Separator

style = get_style({'pointer': 'fg:default'}, style_override=True)

def select_menu(msg, options):
    question = inquirer.select(
        message=msg,
        choices=options,
        pointer='>',
        qmark='',
        amark='',
        cycle=True,
        style=style,
        show_cursor=False,
        transformer=lambda _: '',
    )
    
    @question.register_kb("escape")
    def _(event):
        event.app.exit(result="QUIT")
    
    answer = question.execute()
    return answer


def search_nyaa():
    while True:
        query = input('>> ')
        print('')
        
        if not query:
            print('Please enter a valid search query.')
        else:
            break
    
    nyaa_page = 1
    results = Nyaa.search(
        keyword=query,
        category=1,
        filters=2,
        page=nyaa_page
    )
    
    if not results:
        print('No results found.')
        return
    
    screen_index = 0
    while True:
        start = screen_index * 5
        end = start + 5
        
        if start >= len(results):
            nyaa_page += 1
            more = Nyaa.search(
                keyword=query,
                category=1,
                filters=2,
                page=nyaa_page
            )
            
            if more:
                results.extend(more)
            else:
                screen_index -= 1
                continue
            
        current_slice = results[start:end]
        choices = [
            Choice(value=t, name= f'[{t.seeders} seeders - {t.size}] || {t.name}')
            for t in current_slice
        ]
        
        choices.append(Separator())
        if end < len(results) or len(results) % 75 == 0:
            choices.append(Choice(value="NEXT", name="Next ->"))
        if screen_index > 0:
            choices.append(Choice(value="PREV", name="<- Previous"))

        choices.append(Choice(value="QUIT", name="Cancel"))
        message = f"Results for '{query}' (Page {screen_index + 1}):"
        selection = select_menu(message, choices)
        
        if selection == "NEXT":
            screen_index += 1
        elif selection == "PREV":
            screen_index -= 1
        elif selection == "QUIT":
            return
        else:
            print(f"\nSelected: {selection.name}")
            print(f"Size:     {selection.size}")
            print(f"Seeders:  {selection.seeders}")
        

def main():
    answer = select_menu('', ['Search', 'Optimize', 'Quit'])
    
    if answer == 'Search':
        os.system('cls' if os.name == 'nt' else 'clear')
        print('NyaaPy Torrent Search\n'
              '=====================\n')
        search_nyaa()

if __name__ == '__main__':
    os.system('cls' if os.name == 'nt' else 'clear')
    print('AniMain Horde - A Media And Anime Hording Tool\n'
          '==============================================')
    main()