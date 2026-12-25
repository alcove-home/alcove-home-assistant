"""Consistent action surfaces and centered, bounded labels across device modules."""
def augment(c, Lambda):
    buttons=[]
    def walk(widgets):
        for widget in widgets:
            kind,node=next(iter(widget.items()));identity=node.get('id','')
            if kind=='button' and not identity.startswith(('module_tile_','extra_item_')):
                node.update(shadow_width=0,border_width=0,radius=16)
                buttons.append(identity)
                if identity not in ('design_home','design_back','bed_button','hall_button','design_settings') and not identity.startswith('music_row_'):
                    for child in node.get('widgets',[]):
                        if 'label' in child:
                            label=child['label'];label.update(align='CENTER',text_align='CENTER',bg_opa='TRANSP',width=max(32,node.get('width',100)-16))
                            label.pop('x',None);label.pop('y',None)
                            if identity in ('climate_minus','climate_plus','humidity_minus','humidity_plus'):label['text_font']='design_font_34'
            walk(node.get('widgets',[]))
    walk(c['lvgl']['widgets'])
